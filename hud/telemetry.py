# -*- coding: utf-8 -*-
"""星仿遥测客户端 + 线程安全的状态仓库。"""
from __future__ import annotations

import threading
import time
import collections

import grpc
from google.protobuf.json_format import MessageToDict

from sc.game.telemetry.v1 import api_pb2, api_pb2_grpc


class Store:
    """最新一帧的共享仓库；HUD 和网页广播都从这里取。"""

    def __init__(self):
        self._lock = threading.RLock()
        self._cond = threading.Condition(self._lock)
        self._version = 0
        self._snapshot = {
            "connected": False,
            "connecting": False,
            "error": "",
            "seq": 0,
            "received_at": 0.0,
            "rate": 0.0,
            "data": None,
        }
        self._frame_times = collections.deque(maxlen=80)

    # -- writers -----------------------------------------------------------
    def set_connecting(self, target: str):
        with self._cond:
            self._version += 1
            self._snapshot["connected"] = False
            self._snapshot["connecting"] = True
            self._snapshot["error"] = ""
            self._cond.notify_all()

    def set_error(self, msg: str):
        with self._cond:
            self._version += 1
            self._snapshot["connected"] = False
            self._snapshot["connecting"] = False
            self._snapshot["error"] = msg
            self._snapshot["rate"] = 0.0
            self._frame_times.clear()
            self._cond.notify_all()

    def update(self, data: dict, seq: int):
        now = time.time()
        with self._cond:
            self._frame_times.append(now)
            rate = 0.0
            if len(self._frame_times) >= 2:
                span = self._frame_times[-1] - self._frame_times[0]
                if span > 0.2:
                    rate = (len(self._frame_times) - 1) / span
            self._version += 1
            self._snapshot = {
                "connected": True,
                "connecting": False,
                "error": "",
                "seq": seq,
                "received_at": now,
                "rate": rate,
                "data": data,
            }
            self._cond.notify_all()

    # -- readers -----------------------------------------------------------
    def snapshot(self) -> dict:
        with self._lock:
            return self._snapshot

    def versioned(self) -> tuple[int, dict]:
        with self._lock:
            return self._version, self._snapshot

    def wait_newer(self, version: int, timeout: float = 1.0) -> tuple[int, dict]:
        with self._cond:
            if self._version == version:
                self._cond.wait(timeout)
            return self._version, self._snapshot


class TelemetryClient:
    """后台线程：连游戏本机遥测口，20Hz 读帧。断线自动重连。"""

    def __init__(self, store: Store, target: str = "127.0.0.1:2942",
                 passphrase: str = "", on_change=None):
        self.store = store
        self._target = target
        self._passphrase = passphrase
        self._thread = None
        self._stop = threading.Event()
        self._call = None
        self._lock = threading.Lock()
        self.on_change = on_change

    def start(self, target: str | None = None, passphrase: str | None = None):
        self.stop()
        if target is not None:
            self._target = target
        if passphrase is not None:
            self._passphrase = passphrase
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="sc-telemetry", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        call = self._call
        if call is not None:
            try:
                call.cancel()
            except Exception:
                pass
        t = self._thread
        if t is not None and t.is_alive() and t is not threading.current_thread():
            t.join(timeout=1.5)
        self._thread = None
        self._call = None

    def _run(self):
        target = self._target
        passphrase = self._passphrase
        backoff = 0.8
        # 只在刚启动/重连时显示一次“连接中”，之后断线重试期间保持“未连接”，
        # 否则每次重试都在 连接中↔未连接 之间跳，控制面板跟着闪。
        self.store.set_connecting(target)
        while not self._stop.is_set():
            channel = grpc.insecure_channel(target)
            try:
                stub = api_pb2_grpc.GameTelemetryServiceStub(channel)
                md = (("authorization", "Bearer " + passphrase),)
                call = stub.TelemetryStream(api_pb2.TelemetryStreamRequest(), metadata=md)
                with self._lock:
                    self._call = call
                backoff = 0.8
                for resp in call:
                    if self._stop.is_set():
                        break
                    try:
                        data = MessageToDict(resp, preserving_proto_field_name=True)
                        seq = int(resp.header.sequence) if resp.HasField("header") else 0
                    except Exception as exc:  # noqa: BLE001
                        self.store.set_error("解码失败: %s" % exc)
                        continue
                    self.store.update(data, seq)
            except grpc.RpcError as exc:
                if self._stop.is_set():
                    break
                code = exc.code().name if hasattr(exc.code(), "name") else str(exc.code())
                detail = exc.details() or ""
                if code == "UNAUTHENTICATED":
                    msg = "口令不对或已更换（UNAUTHENTICATED）"
                elif code == "UNAVAILABLE":
                    msg = "连不上（UNAVAILABLE）——游戏和遥测开关开了吗"
                else:
                    msg = "%s %s" % (code, detail)
                self.store.set_error(msg)
            except Exception as exc:  # noqa: BLE001
                if self._stop.is_set():
                    break
                self.store.set_error(str(exc))
            finally:
                with self._lock:
                    self._call = None
                try:
                    channel.close()
                except Exception:
                    pass
            if self._stop.wait(backoff):
                break
            backoff = min(3.0, backoff * 1.5)

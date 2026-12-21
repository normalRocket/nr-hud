using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Windows.Forms;

namespace NRHUDLauncher
{
    // 单文件启动器：把内嵌的 onedir 包解到 %LOCALAPPDATA%\NRHUD\app-<版本>，
    // 再启动里面的 NRHUD.exe。若该位置不可写（某些机器的目录策略），
    // 退而解到 exe 同级的 NRHUD_data\app-<版本>。
    static class Program
    {
        const string Version = "0.3.11";

        static string Prepare(string root)
        {
            string dest = Path.Combine(root, "app-" + Version);
            string inner = Path.Combine(dest, "NRHUD");
            string exe = Path.Combine(inner, "NRHUD.exe");
            string marker = Path.Combine(dest, ".complete");
            if (File.Exists(exe) && File.Exists(marker)) return exe;

            Directory.CreateDirectory(root);
            string tmp = Path.Combine(root, "app-" + Version + ".tmp-" + Process.GetCurrentProcess().Id);
            if (Directory.Exists(tmp)) Directory.Delete(tmp, true);
            Directory.CreateDirectory(tmp);

            Assembly asm = Assembly.GetExecutingAssembly();
            using (Stream s = asm.GetManifestResourceStream("NRHUD.payload.zip"))
            {
                if (s == null) throw new Exception("内嵌的 payload 缺失");
                using (ZipArchive za = new ZipArchive(s, ZipArchiveMode.Read))
                {
                    string fullTmp = Path.GetFullPath(tmp);
                    foreach (ZipArchiveEntry e in za.Entries)
                    {
                        string rel = e.FullName.Replace('/', Path.DirectorySeparatorChar);
                        string target = Path.GetFullPath(Path.Combine(tmp, rel));
                        if (!target.StartsWith(fullTmp, StringComparison.OrdinalIgnoreCase))
                            throw new Exception("压缩包条目路径不对: " + e.FullName);
                        if (rel.EndsWith(Path.DirectorySeparatorChar.ToString()))
                        {
                            Directory.CreateDirectory(target);
                            continue;
                        }
                        Directory.CreateDirectory(Path.GetDirectoryName(target));
                        e.ExtractToFile(target, true);
                    }
                }
            }
            File.WriteAllText(Path.Combine(tmp, ".complete"), Version);

            bool ok = false;
            try
            {
                if (Directory.Exists(dest)) Directory.Delete(dest, true);
                Directory.Move(tmp, dest);
                ok = true;
            }
            catch
            {
                // 另一个实例可能正好解压完了
                if (File.Exists(exe) && File.Exists(marker)) ok = true;
                else throw;
            }
            finally
            {
                if (ok && Directory.Exists(tmp))
                {
                    try { Directory.Delete(tmp, true); } catch { }
                }
            }
            return exe;
        }

        [STAThread]
        static int Main()
        {
            try
            {
                string localRoot = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "NRHUD");
                string exeDir = Path.GetDirectoryName(Application.ExecutablePath);
                string[] roots = { localRoot, Path.Combine(exeDir, "NRHUD_data") };
                Exception last = null;
                foreach (string root in roots)
                {
                    try
                    {
                        string exe = Prepare(root);
                        // 配置：启动器旁边有 config.json 就用它（便携/测试）；
                        // 否则用 root\config.json（跨版本保留；第一次从旧 app-* 目录迁过来）
                        string launcherCfg = Path.Combine(exeDir, "config.json");
                        string cfgPath;
                        if (File.Exists(launcherCfg))
                        {
                            cfgPath = launcherCfg;
                        }
                        else
                        {
                            string stableCfg = Path.Combine(root, "config.json");
                            if (!File.Exists(stableCfg))
                            {
                                try
                                {
                                    string best = null;
                                    DateTime bestT = DateTime.MinValue;
                                    foreach (string f in Directory.GetFiles(root, "config.json", SearchOption.AllDirectories))
                                    {
                                        if (string.Equals(Path.GetFullPath(f), Path.GetFullPath(stableCfg), StringComparison.OrdinalIgnoreCase))
                                            continue;
                                        DateTime t = File.GetLastWriteTimeUtc(f);
                                        if (t > bestT) { bestT = t; best = f; }
                                    }
                                    if (best != null) File.Copy(best, stableCfg, false);
                                }
                                catch { }
                            }
                            cfgPath = stableCfg;
                        }
                        Environment.SetEnvironmentVariable("NRHUD_CONFIG", cfgPath);
                        Process.Start(new ProcessStartInfo
                        {
                            FileName = exe,
                            WorkingDirectory = Path.GetDirectoryName(exe),
                            UseShellExecute = true
                        });
                        return 0;
                    }
                    catch (Exception ex)
                    {
                        last = ex;
                    }
                }
                throw last ?? new Exception("没有可用的解压目录");
            }
            catch (Exception ex)
            {
                try
                {
                    string logDir = Path.Combine(
                        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "NRHUD");
                    Directory.CreateDirectory(logDir);
                    File.AppendAllText(Path.Combine(logDir, "launcher_error.log"),
                        DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + " " + ex.ToString() + "\r\n");
                }
                catch { }
                MessageBox.Show("NR HUD 启动失败：\n" + ex.Message, "NR HUD",
                    MessageBoxButtons.OK, MessageBoxIcon.Error);
                return 1;
            }
        }
    }
}

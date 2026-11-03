using System.Linq;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace Elderglen.EditorTools
{
    /// <summary>Batch-mode builds for every platform.</summary>
    public static class BuildScript
    {
        static string[] Scenes => new[] { ProjectSetup.MainScene };

        [MenuItem("Elderglen/Build/Linux")] public static void BuildLinux() => Build(BuildTarget.StandaloneLinux64, "Builds/Linux/Elderglen.x86_64");
        [MenuItem("Elderglen/Build/Windows")] public static void BuildWindows() => Build(BuildTarget.StandaloneWindows64, "Builds/Windows/Elderglen.exe");

        [MenuItem("Elderglen/Build/macOS")]
        public static void BuildMac()
        {
            EditorUserBuildSettings.SetPlatformSettings(BuildPipeline.GetBuildTargetName(BuildTarget.StandaloneOSX), "Architecture", "x64ARM64");
            Build(BuildTarget.StandaloneOSX, "Builds/macOS/Elderglen.app");
        }

        [MenuItem("Elderglen/Build/Android")]
        public static void BuildAndroid()
        {
            EditorUserBuildSettings.buildAppBundle = false;
            EditorUserBuildSettings.androidBuildSubtarget = MobileTextureSubtarget.ASTC;
            Build(BuildTarget.Android, "Builds/Android/Elderglen.apk");
        }

        /// <summary>Writes an Xcode project; open it on a Mac to sign and run on a device.</summary>
        [MenuItem("Elderglen/Build/iOS (Xcode project)")]
        public static void BuildIOS() => Build(BuildTarget.iOS, "Builds/iOS");

        [MenuItem("Elderglen/Build/WebGL")] public static void BuildWebGL() => Build(BuildTarget.WebGL, "Builds/WebGL");

        static void Build(BuildTarget target, string path)
        {
            var group = BuildPipeline.GetBuildTargetGroup(target);
            if (!BuildPipeline.IsBuildTargetSupported(group, target))
            {
                Debug.LogError($"[EG] can't build {target}: module not installed");
                Quit(false);
                return;
            }
            ProjectSetup.ApplySettings();
            StampCommit();
            if (target == BuildTarget.WebGL)
            {
                // static hosting (GitHub Pages) can't set Content-Encoding: Brotli files with the JS decompression fallback
                PlayerSettings.WebGL.compressionFormat = WebGLCompressionFormat.Brotli;
                PlayerSettings.WebGL.decompressionFallback = true;
                PlayerSettings.WebGL.dataCaching = true;
                PlayerSettings.WebGL.memoryGrowthMode = WebGLMemoryGrowthMode.Geometric;
                PlayerSettings.WebGL.maximumMemorySize = 4096;
                PlayerSettings.WebGL.exceptionSupport = WebGLExceptionSupport.None;
                PlayerSettings.WebGL.nameFilesAsHashes = false;
            }
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = Scenes,
                locationPathName = path,
                target = target,
                options = BuildOptions.None,
            });
            var s = report.summary;
            Debug.Log($"[EG] {target} build {s.result}: {s.totalSize / (1024 * 1024)} MB, {s.totalErrors} errors, {s.totalTime}");
            if (s.result != BuildResult.Succeeded)
                foreach (var step in report.steps)
                    foreach (var m in step.messages.Where(m => m.type == LogType.Error || m.type == LogType.Exception))
                        Debug.Log("[EG] build error: " + m.content);
            Quit(s.result == BuildResult.Succeeded);
        }

        static void StampCommit()
        {
            try
            {
                var p = System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo("git", "rev-parse --short HEAD")
                { RedirectStandardOutput = true, UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = System.IO.Path.GetDirectoryName(Application.dataPath) });
                string head = p.StandardOutput.ReadToEnd().Trim();
                p.WaitForExit();
                System.IO.File.WriteAllText("Assets/Game/Resources/BuildInfo.txt", head + "\n");
                AssetDatabase.ImportAsset("Assets/Game/Resources/BuildInfo.txt");
            }
            catch { }
        }

        static void Quit(bool ok)
        {
            if (Application.isBatchMode && System.Environment.GetCommandLineArgs().Contains("-executeMethod"))
                EditorApplication.Exit(ok ? 0 : 1);
        }
    }
}

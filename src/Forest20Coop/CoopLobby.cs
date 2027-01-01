// Forest20Cap - The Forest 1-20 player cap mod for ModAPI (v1.11b / v1.12)
// Copyright (C) 2027 Forest20Cap contributors. Licensed under MIT.
//
// Injection target: CoopSteamNGUI (Assembly-CSharp.dll)
//   - GetHostPlayersMax() : clamp host lobby cap to [1, 20]
//   - Awake()             : unlock lobby name length, restore saved cap
//   - OnGUI()             : F8 toggleable 1-20 cap control panel
// All state is stored in fields added to CoopSteamNGUI by ModAPI; no external
// assemblies or game binaries are shipped with this mod.

using System;
using System.IO;
using TheForest.Utils;
using UnityEngine;

namespace Forest20Cap
{
    public class CoopLobby : CoopSteamNGUI
    {
        private const int MinPlayers = 1;
        private const int MaxPlayers = 20;
        private const int WarnAbove = 12;

        private static bool s_panelVisible;
        private static bool s_initialized;
        private static int s_requestedCap;
        private static float s_sliderValue;
        private static string s_lastError;

        private static string ConfigPath()
        {
            string baseDir = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            return Path.Combine(Path.Combine(baseDir, "Forest20Cap"), "cap.cfg");
        }

        private static int Clamp(int value)
        {
            if (value < MinPlayers) return MinPlayers;
            if (value > MaxPlayers) return MaxPlayers;
            return value;
        }

        private static int LoadCap(int fallback)
        {
            try
            {
                string path = ConfigPath();
                if (File.Exists(path))
                {
                    string content = File.ReadAllText(path).Trim();
                    int parsed;
                    if (int.TryParse(content, out parsed))
                    {
                        return Clamp(parsed);
                    }
                }
            }
            catch (Exception e)
            {
                s_lastError = e.Message;
            }
            return Clamp(fallback);
        }

        private static void SaveCap(int value)
        {
            try
            {
                string path = ConfigPath();
                string dir = Path.GetDirectoryName(path);
                if (!Directory.Exists(dir))
                {
                    Directory.CreateDirectory(dir);
                }
                File.WriteAllText(path, value.ToString());
                s_lastError = "";
            }
            catch (Exception e)
            {
                s_lastError = e.Message;
            }
        }

        private void ApplyCap(int value)
        {
            int cap = Clamp(value);
            s_requestedCap = cap;
            s_sliderValue = (float)cap;
            _hostMaxPlayers = cap.ToString();

            if (_lobbySetupScreen != null && _lobbySetupScreen._playerCountInput != null)
            {
                _lobbySetupScreen._playerCountInput.value = cap.ToString();
            }

            SaveCap(cap);
        }

        protected override void Awake()
        {
            base.Awake();

            if (!GameSetup.IsMpServer)
            {
                return;
            }

            try
            {
                if (_lobbySetupScreen != null && _lobbySetupScreen._gameNameInput != null)
                {
                    _lobbySetupScreen._gameNameInput.characterLimit = int.MaxValue;
                }
            }
            catch (Exception e)
            {
                s_lastError = e.Message;
            }

            if (!s_initialized)
            {
                s_initialized = true;
                int fromLobby = 8;
                if (!string.IsNullOrEmpty(_hostMaxPlayers))
                {
                    int parsed;
                    if (int.TryParse(_hostMaxPlayers, out parsed))
                    {
                        fromLobby = parsed;
                    }
                }

                int cap = LoadCap(fromLobby);
                ApplyCap(cap);
                s_panelVisible = true;
                Debug.Log("[Forest20Cap] Host player cap set to " + cap + " (range 1-20, F8 toggles panel)");
            }
        }

        public override int GetHostPlayersMax()
        {
            int cap = 8;
            if (!string.IsNullOrEmpty(_hostMaxPlayers))
            {
                int parsed;
                if (int.TryParse(_hostMaxPlayers, out parsed))
                {
                    cap = parsed;
                }
                else
                {
                    cap = LoadCap(8);
                }
            }
            else
            {
                cap = LoadCap(8);
            }

            cap = Clamp(cap);
            s_requestedCap = cap;
            s_sliderValue = (float)cap;
            return cap;
        }

        private void OnGUI()
        {
            if (!GameSetup.IsMpServer)
            {
                return;
            }

            if (Input.GetKeyDown(KeyCode.F8))
            {
                s_panelVisible = !s_panelVisible;
            }

            if (!s_panelVisible)
            {
                return;
            }

            GUILayout.BeginArea(new Rect(20f, 20f, 330f, 265f));
            GUILayout.Label("[Forest20Cap] Host Player Limit (1-20)");
            GUILayout.Label("Current max players: " + GetHostPlayersMax());

            float next = GUILayout.HorizontalSlider(s_sliderValue, (float)MinPlayers, (float)MaxPlayers);
            int rounded = (int)Math.Round((double)next);
            if (rounded != s_requestedCap)
            {
                ApplyCap(rounded);
            }

            GUILayout.BeginHorizontal();
            if (GUILayout.Button("4", GUILayout.Width(45f))) ApplyCap(4);
            if (GUILayout.Button("8", GUILayout.Width(45f))) ApplyCap(8);
            if (GUILayout.Button("12", GUILayout.Width(45f))) ApplyCap(12);
            if (GUILayout.Button("16", GUILayout.Width(45f))) ApplyCap(16);
            if (GUILayout.Button("20", GUILayout.Width(45f))) ApplyCap(20);
            GUILayout.EndHorizontal();

            if (GetHostPlayersMax() > WarnAbove)
            {
                GUILayout.Label("Warning: >12 players may cause lag / desync.");
            }

            if (!string.IsNullOrEmpty(s_lastError))
            {
                GUILayout.Label("Config error: " + s_lastError);
            }

            GUILayout.Label("F8: show/hide | Saved: " + ConfigPath());
            GUILayout.EndArea();
        }
    }
}

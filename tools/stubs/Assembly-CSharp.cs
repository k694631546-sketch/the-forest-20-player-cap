// Compile-time-only stubs reproducing the exact public signatures used by
// Forest20Cap in The Forest 1.11b / 1.12 (Assembly-CSharp.dll).
// NO game code is included or redistributed; these stubs contain no logic.

using System.Collections.Generic;
using UnityEngine;

public class UIPopupList
{
    public List<string> items;
    public List<object> itemData;
    public string value { get; set; }
    public void AddItem(string item) { }
}

public class CoopSteamNGUI : MonoBehaviour
{
    public class LobbySetupScreen
    {
        public UIPopupList _playerCountInput;
    }

    public string _hostMaxPlayers;
    public LobbySetupScreen _lobbySetupScreen;

    protected virtual void Awake() { }
    public virtual int GetHostPlayersMax() { return 8; }
}

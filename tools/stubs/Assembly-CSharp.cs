// Compile-time-only stubs reproducing the exact public signatures used by
// Forest20Cap in The Forest 1.11b / 1.12 (Assembly-CSharp.dll).
// NO game code is included or redistributed; these stubs contain no logic.

using UnityEngine;

public class UIInput
{
    public int characterLimit;
}

public class UIPopupList
{
    public string value { get; set; }
}

public class CoopSteamNGUI : MonoBehaviour
{
    public class LobbySetupScreen
    {
        public UIInput _gameNameInput;
        public UIPopupList _playerCountInput;
    }

    public string _hostMaxPlayers;
    public LobbySetupScreen _lobbySetupScreen;

    protected virtual void Awake() { }
    public virtual int GetHostPlayersMax() { return 8; }
}

namespace TheForest.Utils
{
    public static class GameSetup
    {
        public static bool IsMpServer { get { return false; } }
    }
}

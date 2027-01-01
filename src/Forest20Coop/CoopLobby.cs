// Forest20Cap - The Forest 1-20 player cap mod for ModAPI (v1.11b / v1.12)
// Author: HunNingTuu | Copyright (C) 2027 HunNingTuu. Licensed under MIT.
//
// No custom UI, no hotkeys, no config files: the vanilla "Create Multiplayer
// Game" player-count dropdown is extended to 1..20, and GetHostPlayersMax()
// no longer clamps the host lobby to 8 players. The original game interface
// and flow remain completely unchanged.

using System;
using UnityEngine;

namespace Forest20Cap
{
    public class CoopLobby : CoopSteamNGUI
    {
        private const int MinPlayers = 1;
        private const int MaxPlayers = 20;

        private void ExpandPlayerCountOptions()
        {
            if (_lobbySetupScreen == null || _lobbySetupScreen._playerCountInput == null)
            {
                return;
            }

            UIPopupList list = _lobbySetupScreen._playerCountInput;
            if (list.items == null)
            {
                return;
            }

            if (list.items.Count == MaxPlayers && list.items.Contains("1") && list.items.Contains("20"))
            {
                return;
            }

            list.items.Clear();
            if (list.itemData != null)
            {
                list.itemData.Clear();
            }
            for (int i = MinPlayers; i <= MaxPlayers; i++)
            {
                list.AddItem(i.ToString());
            }
        }

        protected override void Awake()
        {
            ExpandPlayerCountOptions();
            base.Awake();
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
            }
            if (cap < MinPlayers)
            {
                return MinPlayers;
            }
            if (cap > MaxPlayers)
            {
                return MaxPlayers;
            }
            return cap;
        }
    }
}

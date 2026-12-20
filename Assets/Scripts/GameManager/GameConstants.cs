using UnityEngine;

namespace GameManager
{
	// Strings and indexes that have to match what's set up in the Editor (tags, layers, scenes, object names, audio clips).
	// Keep these in sync with the Tag Manager, Build Settings, scene hierarchies and the AudioManager's clip list.

	public static class Tags
	{
		public const string Player = "Player";
		public const string Enemy = "Enemy";
		public const string Wall = "Wall";
		public const string Platform = "Platform";
	}

	public static class Layers
	{
		public static int Player => LayerMask.NameToLayer("Player");
		public static int Enemies => LayerMask.NameToLayer("Enemies");
		public static int AffectedPlatforms => LayerMask.NameToLayer("Affected Platforms");

		// Mask used by enemy vision to check line of sight to the Player
		public static int EnemyLineOfSightMask => LayerMask.GetMask("Player", "Platforms", "Affected Platforms");

		// Bitwise check to see if the given layer is part of the given mask
		public static bool IsInMask(int layer, LayerMask mask) => (mask & (1 << layer)) != 0;
	}

	public static class ObjectNames
	{
		public const string GuardActual = "Guard Actual";
		public const string SentryActual = "Sentry Actual";
		public const string Backside = "Backside";
		public const string Player = "Player";
		public const string ExtremeForce = "Extreme Force";
	}

	public static class SceneNames
	{
		public const string MainMenu = "Main Menu";
	}

	public static class PrefsKeys
	{
		public const string MainMenuSetting = "MainMenuSetting";
	}

	// Indexes of the menus under each scene's Canvas (see MenuSwitcher)
	public static class MenuIndexes
	{
		// Main Menu scene
		public const int TitleCard = 0;
		public const int MainMenu = 1;
		public const int LevelSelect = 2;
		public const int Credits = 3;

		// Level scenes
		public const int InGameHud = 0;
		public const int Pause = 1;
		public const int MissionComplete = 2;
		public const int MissionFailed = 3;
	}

	// Clip names as set up on the AudioManager
	public static class SoundNames
	{
		public const string Alarm = "Alarm";
		public const string CorruptedGuardDeath = "Corrupted Guard Death";
		public const string ExtremeForce = "Extreme Force";
		public const string GuardHurt = "Guard Hurt";
		public const string GuardSurprise = "Guard Surprise";
		public const string HellfireBlast = "Hellfire Blast";
		public const string Mimic = "Mimic";
		public const string PlayerDeath = "Player Death";
		public const string PlayerHurt = "Player Hurt";
		public const string Select = "Select";
		public const string ShadowSink = "Shadow Sink";
		public const string Stasis = "Stasis";
		public const string Swipe = "Swipe";
		public const string Swish = "Swish";
		public const string Traitor = "Traitor";
		public const string Translocation = "Translocation";

		// Gadgets
		public const string GadgetThrow = "Gadget Throw";
		public const string GrenadeBounce = "Grenade Bounce";
		public const string GrenadeExplosion = "Grenade Explosion";
		public const string KnifeHitFlesh = "Knife Hit Flesh";
		public const string KnifeHitWall = "Knife Hit Wall";
		public const string SmokeBomb = "Smoke Bomb";
	}

	// Legacy Input Manager axes (Project Settings > Input Manager)
	public static class InputNames
	{
		public const string ThrowGadget = "Throw Gadget";
		public const string CycleGadget = "Cycle Gadget";
		public const string MouseX = "Mouse X";
		public const string MouseY = "Mouse Y";
		public const string Exit = "Exit";
	}
}

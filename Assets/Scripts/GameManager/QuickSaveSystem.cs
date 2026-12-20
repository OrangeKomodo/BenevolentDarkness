using AI;
using Gadgets;
using Items;
using Player;
using UnityEngine;

namespace GameManager
{
	public class QuickSaveSystem : Singleton<QuickSaveSystem>
	{
		public Transform Player;
		public Transform EnemiesHolder;
		public Transform ItemsHolder;

		// Wait a moment after the level loads before taking the starting Quick Save
		private const float StartingSaveDelay = 0.1f;

		private PlayerController _playerController;
		private Enemy[] _enemies;
		private ItemManager _itemManager;

		private bool _started = false;

		private void Start()
		{
			_playerController = Player.GetComponent<PlayerController>();
			_enemies = EnemiesHolder.GetComponentsInChildren<Enemy>();
			_itemManager = ItemsHolder.GetComponent<ItemManager>();
		}

		private void Update()
		{
			if (!_started && Time.timeSinceLevelLoad > StartingSaveDelay)
			{
				QuickSaveAll();
				_started = true;
			}

			if (Input.GetKeyDown(KeyCode.F5))
			{
				// Only allow saving while alive, in-game, and not noticed by any enemy
				if (_playerController.GetStatus() && MenuSwitcher.Instance.SelectedMenu == MenuIndexes.InGameHud && !AnyEnemySuspicious())
				{
					QuickSaveAll();
				}
			}
			else if (Input.GetKeyDown(KeyCode.F9))
			{
				QuickLoadAll();
			}
		}

		private bool AnyEnemySuspicious()
		{
			for (int enemyIndex = 0; enemyIndex < _enemies.Length; enemyIndex++)
			{
				if (_enemies[enemyIndex].SuspicionPercentage > 0f)
				{
					return true;
				}
			}

			return false;
		}

		private void QuickSaveAll()
		{
			MoralitySystem.Instance.QuickSave();
			_playerController.QuickSave();

			for (int enemyIndex = 0; enemyIndex < _enemies.Length; enemyIndex++)
			{
				_enemies[enemyIndex].QuickSave();
			}

			_itemManager.QuickSave();
		}

		public void QuickLoadAll()
		{
			// Loading can happen from the Pause or Mission Failed menus, so get back into the game properly
			Time.timeScale = 1f;
			Cursor.lockState = CursorLockMode.Locked;
			Cursor.visible = false;
			MenuSwitcher.Instance.LoadMenu(MenuIndexes.InGameHud);
			MoralitySystem.Instance.QuickLoad();

			// Knives, bombs and smoke still in the world belong to the timeline being abandoned
			ThrownGadget.ClearAll();
			SmokeCloud.ClearAll();

			_playerController.QuickLoad();

			for (int enemyIndex = 0; enemyIndex < _enemies.Length; enemyIndex++)
			{
				_enemies[enemyIndex].QuickLoad();
			}

			_itemManager.QuickLoad();

			// Saves are only made while nothing is chasing the Player, so silence any alarm that's still going
			AudioManager.Instance.StopSound(SoundNames.Alarm);
		}
	}
}

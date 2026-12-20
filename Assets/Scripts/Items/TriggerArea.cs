using GameManager;
using Player;
using UnityEngine;

namespace Items
{
	public class TriggerArea : MonoBehaviour
	{
		// What happens when the Player enters the area (set as a number in the Inspector)
		private const int Level1End = 0;
		private const int Level2End = 1;
		private const int Level3End = 2;
		private const int DeathArea = 3;
		private const int FallingArea = 4;

		public int FunctionNumber;
		public bool SingleTrigger = false;
		public bool Triggered = false;

		// Death and Falling Areas only ever affect the Player (Enemies launched into one are put back safely)
		public bool IsHazard => FunctionNumber == DeathArea || FunctionNumber == FallingArea;

		private PlayerController _playerController;

		private bool _playerIn = false;

		private void Start()
		{
			_playerController = GameObject.FindGameObjectWithTag(Tags.Player).GetComponent<PlayerController>();
		}

		private void OnTriggerEnter2D(Collider2D otherCollider)
		{
			if (otherCollider.CompareTag(Tags.Player) && !_playerIn)
			{
				_playerIn = true;
				PerformFunction();
			}
		}

		private void OnTriggerExit2D(Collider2D otherCollider)
		{
			if (otherCollider.CompareTag(Tags.Player))
			{
				_playerIn = false;
			}
		}

		private void PerformFunction()
		{
			if (SingleTrigger && Triggered)
			{
				return;
			}

			switch (FunctionNumber)
			{
				case Level1End:
					// Level 1 is complete once the Ledger has been stolen
					if (_playerController.Inventory.Contains("Ledger"))
					{
						ObjectiveSystem.Instance.SetObjectiveStatus(102, Objective.Status.Completed);
						CompleteLevel();
					}
					break;
				case Level2End:
					// Level 2 is complete once the Chalice has been stolen
					if (_playerController.Inventory.Contains("Chalice"))
					{
						ObjectiveSystem.Instance.SetObjectiveStatus(202, Objective.Status.Completed);
						CompleteLevel();
					}
					break;
				case Level3End:
					CompleteLevel();
					break;
				case DeathArea:
					_playerController.TakeHit(DamageSystem.LivingEntity.InstantKillDamage);
					Triggered = true;
					break;
				case FallingArea:
					_playerController.IsFalling(true);
					Triggered = true;
					break;
			}
		}

		private void CompleteLevel()
		{
			MenuSwitcher.Instance.LoadMenu(MenuIndexes.MissionComplete);
			_playerController.Freeze(true);
			Triggered = true;
		}
	}
}

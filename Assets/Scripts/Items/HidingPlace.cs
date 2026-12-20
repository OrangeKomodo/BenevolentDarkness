using GameManager;
using Player;
using UnityEngine;

namespace Items
{
	public class HidingPlace : Item
	{
		public enum PlaceType
		{
			UnderTable,
			InWardrobe
		}

		public PlaceType Place;
		public Transform Center;
		public bool IsHiding;

		private PlayerController _playerController;

		private void Start()
		{
			_playerController = GameObject.FindGameObjectWithTag(Tags.Player).GetComponent<PlayerController>();
		}

		public override void Interact()
		{
			if (IsHiding)
			{
				SetPlayerIsHiding(false);
				return;
			}

			_playerController.transform.position = Center.position;
			SetPlayerIsHiding(true);
		}

		// Put the Player back in (or out of) this hiding place when Quick Loading
		public void RestoreHiding(bool isHiding)
		{
			if (IsHiding == isHiding || _playerController == null)
			{
				IsHiding = isHiding;
				return;
			}

			SetPlayerIsHiding(isHiding);
		}

		private void SetPlayerIsHiding(bool newState)
		{
			IsHiding = newState;
			_playerController.IsInHidingPlace(IsHiding);
		}
	}
}

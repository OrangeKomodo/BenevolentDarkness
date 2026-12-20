using AI.Guard;
using GameManager;
using UnityEngine;

namespace Spells
{
	public class Traitor : AimedSpell
	{
		public SpriteRenderer TraitorMarker;

		public float MaxTransferDistance;

		public Color CanCorrupt = Color.white;
		public Color CanNotCorrupt = Color.gray;

		public LayerMask WhatAreEnemies;

		private bool _canTransfer = false;

		protected override void Start()
		{
			base.Start();

			// Show the Marker and prevent the Player from attacking while aiming the Traitor
			TraitorMarker.gameObject.SetActive(true);
			PlayerController.CanAttack = false;
		}

		private void Update()
		{
			// If the Traitor was aborted, end the spell
			if (AbortPressed)
			{
				EndTraitor();
				return;
			}

			// If the Player releases the spell input before the Traitor is consummated, end the spell
			if (SpellInput < SpellInputHeldThreshold)
			{
				SpellCaster.EndSpell(SpellCasting.SpellNames.Traitor);
				return;
			}

			if (!ShouldUpdateMarker())
			{
				return;
			}

			UpdateMarkerPosition();
		}

		private void UpdateMarkerPosition()
		{
			// If the cursor is not in a valid location, abort
			if (!TryAim(MaxTransferDistance, WhatIsGround | WhatIsWall | WhatAreEnemies, out Vector2 aimPoint, out RaycastHit2D playerRayHit))
			{
				ResetTransfer();
				return;
			}

			// If the raycast hit a Guard, validate the target, target them, and return
			if (IsHitOnMask(playerRayHit, WhatAreEnemies))
			{
				Guard guard = playerRayHit.collider.GetComponentInParent<Guard>();

				if (IsTargetValid(guard))
				{
					TargetGuard(guard);
					return;
				}
			}

			// If no Guard, reset Transfer
			ResetTransfer();

			// If the raycast hit a wall or ceiling, stop the marker there.
			// Otherwise, set the Marker's position to the cursor position or the farthest it can go in that direction
			transform.position = IsHitOnMask(playerRayHit, WhatIsGround | WhatIsWall) ? playerRayHit.point : aimPoint;
		}

		// Clear any transfer progress and reset the Marker color
		private void ResetTransfer()
		{
			TraitorMarker.color = CanNotCorrupt;
			_canTransfer = false;
		}

		// Check if the Guard is valid target: it exists, isn't already corrupted, and isn't incapacitated
		private static bool IsTargetValid(Guard guard)
		{
			return guard != null && guard.State != Guard.GuardState.Corrupted && !guard.IsIncapacitated;
		}

		// Snap the Marker to the given Guard and maintain the connection while Attack is held
		private void TargetGuard(Guard guard)
		{
			transform.position = guard.Head.position;

			// Enable the Transfer if not already
			if (!_canTransfer)
			{
				TraitorMarker.color = CanCorrupt;
				_canTransfer = true;
			}

			// Perform the Corruption
			// This spell does not have a transfer time, the Corruption occurs right when the attack is consummated
			if (Input.GetAxis("Attack") >= 1f)
			{
				PerformTraitor(guard);
			}
		}

		// Corrupt the Guard and end the spell
		private void PerformTraitor(Guard guard)
		{
			PlayerController.PlaySound(SoundNames.Traitor);

			//CORRUPT GUARD HERE
			guard.Corrupt();
			SpellCaster.Corrupted();

			EndTraitor();
		}

		// End the spell, and destroy the Traitor object
		// This spell doesn't end its effects when the effects on the Guard ends
		public void EndTraitor()
		{
			LockCursor();
			PlayerController.CanAttack = true;
			Destroy(gameObject);
		}
	}
}

using AI.Guard;
using GameManager;
using UnityEngine;

namespace Spells
{
	public class Mimic : AimedSpell
	{
		public SpriteRenderer MimicMarker;

		public int ManaTickCost;
		public float ManaDeductTick;

		public float MaxTransferDistance;
		public float TransferTime;
		public bool Disguised;
		public Color CanMimic = Color.white;
		public Color CanNotMimic = Color.gray;

		public LayerMask WhatAreEnemies;

		private const float AttackHeldThreshold = 0.95f;
		private const float ManaDeductTickPerSpellLevel = 0.5f;
		private const float MarkerSizeMin = 0.5f;
		private const float MarkerSizeMax = 1.0f;

		private bool _canTransfer = false;
		private bool _isTransferring = false;
		private float _transferStartTime;
		private float _percentTransferred;
		private bool _ended = false;

		protected override void Start()
		{
			base.Start();

			ManaDeductTick = (SpellCaster.SpellLevel - 1f) * ManaDeductTickPerSpellLevel;

			// Show the Marker and prevent the Player from attacking while aiming the Mimic
			MimicMarker.gameObject.SetActive(true);
			PlayerController.CanAttack = false;
		}

		private void Update()
		{
			// If Disguised, we don't care
			if (Disguised)
			{
				return;
			}

			// If the Mimic was aborted, or the Player releases the spell input before the Mimic completes, end the spell
			if (AbortPressed || SpellInput < SpellInputHeldThreshold)
			{
				SpellCaster.EndSpell(SpellCasting.SpellNames.Mimic);
				return;
			}

			if (!ShouldUpdateMarker())
			{
				return;
			}

			// Perform Marker position and sprite updates
			UpdateMarkerPosition();
			UpdateMarkerSprite();

			// Check if Transfer is completed
			_percentTransferred = Mathf.Clamp01(_percentTransferred);
			if (_percentTransferred < 1f)
			{
				return;
			}

			// Perform Mimic
			PerformMimic();
		}

		// Move the Marker according to the Player's input
		private void UpdateMarkerPosition()
		{
			// If the cursor is not in a valid location, abort
			if (!TryAim(MaxTransferDistance, WhatIsGround | WhatIsWall | WhatAreEnemies, out Vector2 aimPoint, out RaycastHit2D playerRayHit))
			{
				ResetTransfer();
				return;
			}

			// If the raycast hit a Guard, target them, and return
			if (IsHitOnMask(playerRayHit, WhatAreEnemies))
			{
				Guard guard = playerRayHit.collider.GetComponentInParent<Guard>();
				if (guard != null)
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
			MimicMarker.color = CanNotMimic;
			_canTransfer = false;
			_isTransferring = false;
			_percentTransferred = 0;
		}

		// Snap the Marker to the given Guard and maintain the connection while Attack is held
		private void TargetGuard(Guard guard)
		{
			transform.position = guard.Head.position;

			// If the Guard can't be Mimicked, reset the transfer and abort
			if (!guard.CanMimic)
			{
				ResetTransfer();
				return;
			}

			// Enable the Transfer if not already
			if (!_canTransfer)
			{
				MimicMarker.color = CanMimic;
				_canTransfer = true;
			}

			// While Attack is held, update its progress
			if (Input.GetAxis("Attack") >= AttackHeldThreshold)
			{
				// Mark Transfer started if not already
				if (!_isTransferring)
				{
					_transferStartTime = Time.time;
					_isTransferring = true;
				}

				_percentTransferred = (Time.time - _transferStartTime) / TransferTime;

				return;
			}

			// If Attack is released mid-transfer, reset the Transfer
			if (_isTransferring)
			{
				ResetTransfer();
			}
		}

		// Update the Marker's scale as the transfer progresses
		private void UpdateMarkerSprite()
		{
			float markerScale = Mathf.Lerp(MarkerSizeMin, MarkerSizeMax, _percentTransferred);
			MimicMarker.transform.localScale = Vector2.one * markerScale;
		}

		// Complete the Mimic, disguise the Player, and start the mana drain
		private void PerformMimic()
		{
			MimicMarker.gameObject.SetActive(false);
			Disguised = true;
			SpellCaster.Disguised();
			PlayerController.gameObject.layer = Layers.Enemies;

			// DISGUISE HERE
			PlayerController.PlaySound(SoundNames.Mimic);
			PlayerController.InDisguise(true);
			PlayerController.CanAttack = true;

			if (!InputManager.UsingGamepad)
			{
				LockCursor();
			}
		}

		// End the spell, removing the disguise if it was active, and destroy the Mimic object
		public void EndMimic()
		{
			// The spell can be ended from several places in the same frame - only clean up once
			if (_ended)
			{
				return;
			}

			_ended = true;

			// UNDISGUISE
			if (Disguised)
			{
				PlayerController.gameObject.layer = Layers.Player;
				PlayerController.PlaySound(SoundNames.Mimic);
				PlayerController.InDisguise(false);
			}

			// Let the Player attack again and lock the cursor
			PlayerController.CanAttack = true;
			if (!InputManager.UsingGamepad)
			{
				LockCursor();
			}

			Destroy(gameObject);
		}
	}
}

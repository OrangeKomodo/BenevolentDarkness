using GameManager;
using UnityEngine;

namespace Spells
{
	public class Translocation : AimedSpell
	{
		public SpriteRenderer TranslocationMarker;
		public Transform HighPoint;
		public Transform LowPoint;

		public float MaxDistance;
		public float MarkerSpinSpeed;
		public Color CanTranslocate = Color.white;
		public Color CanNotTranslocate = Color.gray;

		// Max distance is BaseDistance + DistancePerSpellLevel * SpellLevel
		private const float BaseDistance = 5f;
		private const float DistancePerSpellLevel = 5f;

		private Transform _playerTransform;
		private Transform _markerTransform;

		private bool _positionValid; // <- This has been made a bit useless since the spell was redesigned to snap to its distance boundary
		private bool _hittingPlatform;
		private Vector2 _normal;

		protected override Color AimRayColor => Color.red;

		protected override void Start()
		{
			base.Start();

			MaxDistance = SpellCaster.SpellLevel * DistancePerSpellLevel + BaseDistance;

			TranslocationMarker.gameObject.SetActive(true);

			_playerTransform = PlayerController.transform;
			_markerTransform = TranslocationMarker.transform;
		}

		private void Update()
		{
			// If the Translocation was aborted, end the spell
			if (AbortPressed)
			{
				EndTranslocation();
				return;
			}

			// If the player uses the Translocation, attempt to perform it and end the spell
			if (SpellInput < SpellInputHeldThreshold)
			{
				TryPerformTranslocation();
				EndTranslocation();
				return;
			}

			if (!ShouldUpdateMarker())
			{
				return;
			}

			// Perform Marker updates
			UpdateMarkerPosition();
			UpdateMarkerSprite();
		}

		// Move the Marker according to the Player's input
		private void UpdateMarkerPosition()
		{
			// If the cursor is not in a valid location, abort
			if (!TryAim(MaxDistance, WhatIsGround | WhatIsWall, out Vector2 aimPoint, out RaycastHit2D playerRayHit))
			{
				return;
			}

			_positionValid = true;

			// If the raycast hit something (like a wall or the ceiling), record data to be used later
			_hittingPlatform = playerRayHit.collider != null;
			if (_hittingPlatform)
			{
				transform.position = playerRayHit.point;
				_normal = playerRayHit.normal;
				return;
			}

			// Set the Marker's position to the cursor position or the farthest it can go in that direction
			transform.position = aimPoint;
		}

		// Perform the Translocation if the position is valid
		private void TryPerformTranslocation()
		{
			if (!_positionValid)
			{
				return;
			}

			PlayerController.PlaySound(SoundNames.Translocation);

			SpellCaster.TranslocationOccured();

			Vector2 finalTranslocationPoint = GetFinalTranslocationPoint();

			// If the Translocation Marker is behind the Player, flip them
			if ((_markerTransform.position.x - _playerTransform.position.x) * _playerTransform.localScale.x < 0)
			{
				PlayerController.Flip();
			}

			_playerTransform.position = finalTranslocationPoint;
		}

		// Get Final Translocation Point
		private Vector2 GetFinalTranslocationPoint()
		{
			// If Ray isn't hitting a horizontal platform, return normal marker location
			if (!_hittingPlatform || _normal.x != 0)
			{
				return _markerTransform.position;
			}

			// If ray is hitting the floor, return the higher transform location
			if (_normal.y >= 1)
			{
				return HighPoint.position;
			}

			// If ray is hitting the ceiling, return the lower transform location
			return LowPoint.position;
		}

		// Update the Marker's color and rotation
		private void UpdateMarkerSprite()
		{
			TranslocationMarker.color = _positionValid ? CanTranslocate : CanNotTranslocate;
			_markerTransform.Rotate(Vector3.forward * MarkerSpinSpeed);
		}

		// End Translocation
		private void EndTranslocation()
		{
			LockCursor();
			SpellCaster.EndSpell(SpellCasting.SpellNames.Translocation);
		}
	}
}

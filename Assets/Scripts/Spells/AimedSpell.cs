using GameManager;
using UnityEngine;

namespace Spells
{
	// Shared aiming for the spells that place a marker with the mouse or the right stick
	// (Translocation, Mimic, Stasis and Traitor).
	public abstract class AimedSpell : Spell
	{
		[Range(0, 100)]
		public float Sensitivity;

		public LayerMask WhatIsGround;
		public LayerMask WhatIsWall;

		// The spell input counts as released once it drops below this
		protected const float SpellInputHeldThreshold = 0.95f;

		private const float MarkerUpdateTime = 0.02f;
		private const float CursorRaycastDistance = 100f;
		private const float SensitivityScale = 50f;

		private Camera _camera;
		private float _nextMarkerUpdate;

		// Color of the debug ray drawn from the Player to the marker
		protected virtual Color AimRayColor => Color.blue;

		protected static float SpellInput => Input.GetAxis("Use Item");

		// Whether the Player has asked to abort the spell
		protected static bool AbortPressed => Input.GetKeyDown(KeyCode.F) || Input.GetButtonDown("Exit");

		protected virtual void Start()
		{
			_camera = Camera.main;

			// If not using a Gamepad, unlock and show the cursor so the Player can aim with the mouse
			if (!InputManager.UsingGamepad)
			{
				Cursor.lockState = CursorLockMode.None;
				Cursor.visible = true;
			}
		}

		// Lock and hide the cursor again now that aiming is done
		protected static void LockCursor()
		{
			Cursor.lockState = CursorLockMode.Locked;
			Cursor.visible = false;
		}

		// Ensure the Marker updates only so often, no matter the framerate.
		protected bool ShouldUpdateMarker()
		{
			if (Time.time < _nextMarkerUpdate)
			{
				return false;
			}

			_nextMarkerUpdate = Time.time + MarkerUpdateTime;
			return true;
		}

		// Aim from the Player towards the cursor, up to maxDistance.
		// aimPoint is the furthest point the marker can reach in that direction, and hit is whatever on hitMask is in the way.
		// Returns false if the cursor is not in a valid location.
		protected bool TryAim(float maxDistance, LayerMask hitMask, out Vector2 aimPoint, out RaycastHit2D hit)
		{
			Vector2 cursorPosition = GetUpdatedCursorPosition();
			RaycastHit2D cursorRayHit = Physics2D.Raycast(cursorPosition, Vector2.zero, CursorRaycastDistance);

			if (!cursorRayHit)
			{
				aimPoint = default;
				hit = default;
				return false;
			}

			// Shoot a raycast from the Player to the cursor to find the farthest valid position in that direction
			Vector2 playerPosition = PlayerController.transform.position;
			Vector2 targetDirection = cursorRayHit.point - playerPosition;
			Vector2 normalizedTargetDirection = targetDirection.normalized;
			float clampedDistance = Mathf.Clamp(targetDirection.magnitude, 0f, maxDistance);

			Debug.DrawRay(playerPosition, normalizedTargetDirection * clampedDistance, AimRayColor);
			hit = Physics2D.Raycast(playerPosition, targetDirection, clampedDistance, hitMask);
			aimPoint = playerPosition + normalizedTargetDirection * clampedDistance;

			return true;
		}

		// Check whether the raycast hit a collider on one of the layers in the given mask
		protected static bool IsHitOnMask(RaycastHit2D raycastHit, LayerMask mask)
		{
			return raycastHit.collider != null && Layers.IsInMask(raycastHit.collider.gameObject.layer, mask);
		}

		// Get the cursor position depending on whether we're using a mouse or a controller
		private Vector3 GetUpdatedCursorPosition()
		{
			if (InputManager.UsingGamepad)
			{
				float sensitivity = Sensitivity / SensitivityScale;
				Vector3 cursorPositionDelta = new Vector3(Input.GetAxis("Mouse X") * sensitivity, Input.GetAxis("Mouse Y") * sensitivity, 0f);

				return transform.position + cursorPositionDelta;
			}

			return _camera.ScreenToWorldPoint(Input.mousePosition);
		}
	}
}

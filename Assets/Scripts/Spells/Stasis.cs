using System.Collections.Generic;
using AI;
using GameManager;
using UnityEngine;

namespace Spells
{
	public class Stasis : AimedSpell
	{
		public float MaxDistance;
		public float Duration;
		public bool StasisOccured;

		public LayerMask WhatAreEnemies;

		private float _stasisStartedTime;

		private readonly List<Enemy> _frozenEnemies = new List<Enemy>();

		protected override Color AimRayColor => Color.orange;

		private void Update()
		{
			if (StasisOccured)
			{
				if (Time.time >= _stasisStartedTime + Duration)
				{
					EndStasis();
				}

				return;
			}

			if (AbortPressed)
			{
				EndStasis();
				return;
			}

			// Releasing the spell input places the Stasis Bubble
			if (SpellInput == 0f)
			{
				PerformStasis();
				return;
			}

			if (!ShouldUpdateMarker())
			{
				return;
			}

			UpdateMarkerPosition();
		}

		// Move the Marker according to the Player's input
		private void UpdateMarkerPosition()
		{
			// If the cursor is not in a valid location, abort
			if (!TryAim(MaxDistance, WhatIsGround | WhatIsWall, out Vector2 aimPoint, out RaycastHit2D playerRayHit))
			{
				return;
			}

			// If the raycast hit a wall or ceiling, stop the marker there.
			// Otherwise, set the Marker's position to the cursor position or the farthest it can go in that direction
			transform.position = playerRayHit.collider != null ? playerRayHit.point : aimPoint;
		}

		private void PerformStasis()
		{
			PlayerController.PlaySound(SoundNames.Stasis);

			Collider2D[] enemiesToFreeze = Physics2D.OverlapCircleAll(transform.position, transform.localScale.x, WhatAreEnemies);
			for (int enemyIndex = 0; enemyIndex < enemiesToFreeze.Length; ++enemyIndex)
			{
				Freeze(enemiesToFreeze[enemyIndex]);
			}

			_stasisStartedTime = Time.time;
			StasisOccured = true;
			SpellCaster.StasisOccured();

			LockCursor();
		}

		// Put the Guard or Sentry owning this collider into Stasis
		private void Freeze(Collider2D enemyCollider)
		{
			Enemy enemy = enemyCollider.GetComponent<Enemy>();
			if (enemy == null || _frozenEnemies.Contains(enemy))
			{
				return;
			}

			enemy.InStasis(true);
			_frozenEnemies.Add(enemy);
		}

		private void EndStasis()
		{
			for (int enemyIndex = 0; enemyIndex < _frozenEnemies.Count; ++enemyIndex)
			{
				if (_frozenEnemies[enemyIndex] != null)
				{
					_frozenEnemies[enemyIndex].InStasis(false);
				}
			}

			_frozenEnemies.Clear();

			LockCursor();

			Destroy(gameObject);
		}

		// Freeze any enemies that walk into the Stasis Bubble while it's active
		private void OnTriggerEnter2D(Collider2D otherCollider)
		{
			if (!StasisOccured)
			{
				return;
			}

			if (!Layers.IsInMask(otherCollider.gameObject.layer, WhatAreEnemies))
			{
				return;
			}

			Freeze(otherCollider);
		}
	}
}

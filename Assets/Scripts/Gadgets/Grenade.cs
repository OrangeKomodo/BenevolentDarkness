using System.Collections.Generic;
using AI;
using AI.Guard;
using GameManager;
using UnityEngine;

namespace Gadgets
{
	// A concussion grenade. It never hurts anyone: enemies close to the blast are thrown up and away
	// (harder the closer they were), land unharmed, reel for a moment and then go looking for whoever threw it.
	// Guards further off only hear it, and come to search the blast area.
	public class Grenade : FusedGadget
	{
		public float BlastRadius = 4.5f;
		public float HearingRadius = 12f;
		// Launch velocity at the centre of the blast (units per second); it falls off towards the edge
		public float LaunchUpSpeed = 9f;
		public float LaunchAwaySpeed = 3.5f;
		[Range(0f, 1f)]
		public float EdgeFalloff = 0.4f;
		public LayerMask WhatAreEnemies;
		// Walls shelter enemies from the blast
		public LayerMask WhatBlocksBlast;
		public GameObject ExplosionPrefab;

		private readonly List<Collider2D> _collidersInRange = new List<Collider2D>();
		private readonly HashSet<Enemy> _affectedEnemies = new HashSet<Enemy>();

		protected override void OnDetonate(Vector2 position)
		{
			AudioManager.Instance.PlaySound(SoundNames.GrenadeExplosion);
			if (ExplosionPrefab != null)
			{
				Instantiate(ExplosionPrefab, position, Quaternion.identity);
			}

			Blast(position);
		}

		// Launch everything in the blast radius, and let Guards in earshot know where it went off.
		public void Blast(Vector2 position)
		{
			ContactFilter2D filter = new ContactFilter2D { useTriggers = false };
			filter.SetLayerMask(WhatAreEnemies);
			int colliderCount = Physics2D.OverlapCircle(position, HearingRadius, filter, _collidersInRange);

			_affectedEnemies.Clear();
			for (int colliderIndex = 0; colliderIndex < colliderCount; colliderIndex++)
			{
				Enemy enemy = _collidersInRange[colliderIndex].GetComponent<Enemy>();
				if (enemy == null || !enemy.GetStatus() || !_affectedEnemies.Add(enemy))
				{
					continue;
				}

				Vector2 enemyPosition = enemy.Collider != null ? (Vector2)enemy.Collider.bounds.center : (Vector2)enemy.transform.position;
				float distance = Vector2.Distance(position, enemyPosition);
				bool sheltered = Physics2D.Linecast(position, enemyPosition, WhatBlocksBlast).collider != null;

				if (distance <= BlastRadius && !sheltered)
				{
					enemy.Launch(GetLaunchVelocity(position, enemyPosition, distance), position);
				}
				else if (enemy is Guard guard)
				{
					guard.HearBlast(position);
				}
			}
		}

		// Up and away from the blast, scaled down linearly with distance (to EdgeFalloff at the edge of the radius).
		private Vector2 GetLaunchVelocity(Vector2 blastPosition, Vector2 enemyPosition, float distance)
		{
			float closeness = 1f - Mathf.Clamp01(distance / BlastRadius);
			float strength = Mathf.Lerp(EdgeFalloff, 1f, closeness);

			float away = enemyPosition.x >= blastPosition.x ? 1f : -1f;
			return new Vector2(away * LaunchAwaySpeed, LaunchUpSpeed) * strength;
		}
	}
}

using AI;
using AI.Guard;
using DamageSystem;
using GameManager;
using Player;
using UnityEngine;

namespace Gadgets
{
	// A thrown knife. It flies in a shallow arc, sticks into the first wall or floor it meets,
	// and wounds the first enemy it hits. Like a stab, a knife in a Guard's back is a kill.
	public class ThrowingKnife : ThrownGadget
	{
		// Damage to an enemy hit from the front (a hit in a Guard's back always kills)
		public float Damage = 40f;
		public float GravityScale = 0.35f;
		public LayerMask WhatAreEnemies;
		public LayerMask WhatIsGround;
		public LayerMask WhatIsWall;

		#region Constants

		// How far the blade sinks into a wall or floor
		private const float EmbedDepth = 0.15f;
		// Stuck knives stay put for a while, then go
		private const float StuckLifetime = 20f;
		// A knife that hasn't hit anything by now has flown off out of the level
		private const float MaxFlightTime = 4f;
		private const int MaxHitsPerStep = 8;

		#endregion

		public override float FlightGravityScale => GravityScale;

		// True once the knife has stuck into a wall or floor
		public bool IsStuck { get; private set; }

		private Vector2 _velocity;
		private float _landTime;
		private ContactFilter2D _hitFilter;
		private readonly RaycastHit2D[] _hits = new RaycastHit2D[MaxHitsPerStep];

		protected override void Awake()
		{
			base.Awake();

			_hitFilter = new ContactFilter2D { useTriggers = false };
			_hitFilter.SetLayerMask(WhatAreEnemies | WhatIsGround | WhatIsWall);
		}

		public override void Throw(Vector2 velocity, PlayerController thrower)
		{
			base.Throw(velocity, thrower);

			_velocity = velocity;
			_landTime = Time.time + MaxFlightTime;
			PointAlongVelocity();
		}

		// The knife moves itself (rather than using a Rigidbody) so it can't tunnel through thin platforms at speed.
		private void FixedUpdate()
		{
			if (IsStuck)
			{
				return;
			}

			if (Time.time > _landTime)
			{
				Destroy(gameObject);
				return;
			}

			float deltaTime = Time.fixedDeltaTime;
			Vector2 position = transform.position;
			Vector2 step = _velocity * deltaTime + 0.5f * deltaTime * deltaTime * Physics2D.gravity * GravityScale;
			_velocity += Physics2D.gravity * (GravityScale * deltaTime);

			int hitCount = Physics2D.Raycast(position, step.normalized, _hitFilter, _hits, step.magnitude);
			for (int hitIndex = 0; hitIndex < hitCount; hitIndex++)
			{
				RaycastHit2D hit = _hits[hitIndex];

				Enemy enemy = hit.collider.GetComponent<Enemy>();
				if (enemy != null)
				{
					if (enemy.GetStatus())
					{
						HitEnemy(enemy);
						return;
					}

					continue;
				}

				if (Layers.IsInMask(hit.collider.gameObject.layer, WhatIsGround | WhatIsWall) && !GadgetPhysics.PassesThrough(hit, _velocity))
				{
					Stick(hit);
					return;
				}
			}

			transform.position = position + step;
			PointAlongVelocity();
		}

		private void HitEnemy(Enemy enemy)
		{
			Guard guard = enemy as Guard;

			// A knife in the back is as lethal as a stab in the back. Anything else is just a wound (and the Guard knows it).
			float damage = guard != null && IsInBackOf(guard) ? LivingEntity.InstantKillDamage : Damage;
			enemy.TakeHit(damage);

			// Sentries are carved stone; the blade just clangs off what's left of them
			AudioManager.Instance.PlaySound(guard != null ? SoundNames.KnifeHitFlesh : SoundNames.KnifeHitWall);
			Destroy(gameObject);
		}

		// The knife is travelling the same way the Guard is facing, so it's coming at their back.
		private bool IsInBackOf(Guard guard)
		{
			float guardFacing = Mathf.Sign(guard.transform.localScale.x);
			return _velocity.x != 0f && Mathf.Sign(_velocity.x) == guardFacing;
		}

		private void Stick(RaycastHit2D hit)
		{
			IsStuck = true;
			transform.position = hit.point + _velocity.normalized * EmbedDepth;

			AudioManager.Instance.PlaySound(SoundNames.KnifeHitWall);
			Destroy(gameObject, StuckLifetime);
		}

		// The sprite's blade points along +x
		private void PointAlongVelocity()
		{
			if (_velocity.sqrMagnitude < 0.0001f)
			{
				return;
			}

			float angle = Mathf.Atan2(_velocity.y, _velocity.x) * Mathf.Rad2Deg;
			transform.rotation = Quaternion.Euler(0f, 0f, angle);
		}
	}
}

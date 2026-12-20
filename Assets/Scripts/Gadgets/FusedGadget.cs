using GameManager;
using Player;
using UnityEngine;

namespace Gadgets
{
	// A thrown bomb that bounces around on its own Rigidbody until its fuse runs out (or, optionally, until it first hits something).
	[RequireComponent(typeof(Rigidbody2D))]
	public abstract class FusedGadget : ThrownGadget
	{
		public float FuseTime = 2f;
		public bool DetonateOnImpact = false;
		// Flickers while the fuse burns
		public SpriteRenderer FuseSpark;

		#region Constants

		// Bounces softer than this make no sound, and bounce sounds can't repeat faster than this
		private const float MinimumBounceSoundSpeed = 1.5f;
		private const float BounceSoundInterval = 0.12f;
		// Bombs spin as they fly (degrees per second at full throw speed)
		private const float SpinSpeed = 540f;
		private const float SparkFlickerRate = 18f;

		#endregion

		public override float FlightGravityScale => GetComponent<Rigidbody2D>().gravityScale;

		protected Rigidbody2D Rigidbody { get; private set; }

		private float _detonateTime;
		private float _nextBounceSoundTime;
		private bool _detonated;

		protected override void Awake()
		{
			base.Awake();

			Rigidbody = GetComponent<Rigidbody2D>();
			_detonateTime = Time.time + FuseTime;
		}

		public override void Throw(Vector2 velocity, PlayerController thrower)
		{
			base.Throw(velocity, thrower);

			Rigidbody.linearVelocity = velocity;
			Rigidbody.angularVelocity = -Mathf.Sign(velocity.x) * SpinSpeed;
			_detonateTime = Time.time + FuseTime;
		}

		protected virtual void Update()
		{
			if (FuseSpark != null)
			{
				FuseSpark.enabled = Mathf.Repeat(Time.time * SparkFlickerRate, 1f) < 0.6f;
			}

			if (Time.time >= _detonateTime)
			{
				Detonate();
			}
		}

		private void OnCollisionEnter2D(Collision2D collision)
		{
			if (DetonateOnImpact)
			{
				Detonate();
				return;
			}

			if (collision.relativeVelocity.magnitude >= MinimumBounceSoundSpeed && Time.time >= _nextBounceSoundTime)
			{
				AudioManager.Instance.PlaySound(SoundNames.GrenadeBounce);
				_nextBounceSoundTime = Time.time + BounceSoundInterval;
			}
		}

		// Set the bomb off now (once).
		public void Detonate()
		{
			if (_detonated)
			{
				return;
			}

			_detonated = true;
			OnDetonate(transform.position);
			Destroy(gameObject);
		}

		protected abstract void OnDetonate(Vector2 position);
	}
}

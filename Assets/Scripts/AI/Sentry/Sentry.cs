using GameManager;
using UnityEngine;

namespace AI.Sentry
{
	public class Sentry : Enemy
	{
		public enum SentryState
		{
			Unaware,
			Chasing,
			Disabled
		}

		public SentryState State = SentryState.Unaware;
		public GameObject SentryStopsHolder;
		public float FlySpeed;
		public float ChaseSpeed;
		public Sprite UnawareSprite;
		public Sprite ChasingSprite;
		public Sprite DisabledSprite;

		// Suspicion rates, in percent per awareness tick
		public float SeesPlayerRate = 5f;
		public float LosesPlayerRate = 1f;

		#region Constants

		private const float ChasingLosesPlayerRate = 1f;
		private const float LosePlayerThreshold = 0.5f;
		// Disable the sentry if going this fast (units per second) or faster when a stop is hit.
		private const float ForceFieldDisableVelocity = 10f;
		private const float FallRaycastPadding = 0.3f;
		// Sentries hover rather than fall, so a blast just stuns them for a while instead of throwing them around.
		private const float BlastStunTime = 3f;

		#endregion

		protected override GameObject StopsHolder => SentryStopsHolder;

		protected override SuspicionMeter.Alert MeterAlert => State switch
		{
			SentryState.Disabled => SuspicionMeter.Alert.Hidden,
			SentryState.Chasing => SuspicionMeter.Alert.Alarmed,
			_ when IsDazed => SuspicionMeter.Alert.Suspicious,
			_ => SuspicionMeter.Alert.Calm
		};

		private Guard.Guard[] _fellowGuards;

		private SpriteRenderer _spriteRenderer;

		private bool _idling;
		private float _idleFinishTime;

		private SentryState _savedState;

		#region Start Functions

		protected override void Start()
		{
			base.Start();

			_spriteRenderer = GetComponent<SpriteRenderer>();
			_fellowGuards = Floor.GetComponentsInChildren<Guard.Guard>();
		}

		#endregion

		#region Update Functions

		private void Update()
		{
			if (PlayerDead)
			{
				return;
			}

			// If disabled, have the sentry fall to the ground. Then nothing matters.
			if (State == SentryState.Disabled)
			{
				HandleIncapacitation();
				HandleFallToGround(transform.localScale.y / 2f + FallRaycastPadding);
				return;
			}

			// If in a force field, record the fastest speed traveled and stop any other updates.
			if (UpdateDisplacement())
			{
				return;
			}

			// While stunned, hang in the air with the lens dimmed.
			if (UpdateDaze())
			{
				return;
			}

			if (IsInStasis)
			{
				return;
			}

			PlayerAwareness();

			if (State == SentryState.Unaware)
			{
				HandleEnemyPatrol();
			}

			if (State == SentryState.Chasing)
			{
				_spriteRenderer.sprite = ChasingSprite;
				ChasePlayer();
			}
		}

		// Handle Sentry Hover
		private void HandleEnemyPatrol()
		{
			if (!_idling)
			{
				_spriteRenderer.sprite = UnawareSprite;
				MoveTowardsX(NextStop.position, FlySpeed);
				return;
			}

			if (Time.time > _idleFinishTime)
			{
				_idling = false;
			}
		}

		#endregion

		#region Idle Functions

		// Take information from the Sentry Stop once one has been reached to determine the Sentry's behavior.
		public void StopReached(float idleTime, Transform nextStop)
		{
			if (Dead || IsInStasis || IsDisplaced || State == SentryState.Chasing)
			{
				return;
			}

			NextStop = nextStop;

			if (idleTime <= 0f)
			{
				return;
			}

			//Stops the Sentry in place for a set amount of time while patrolling.
			_idleFinishTime = Time.time + idleTime;
			_idling = true;
		}

		#endregion

		#region Player Perception Functions

		//Takes information from the Sentry Vision and uses it to determine the Sentry's behavior.
		private void PlayerAwareness()
		{
			// Ensure the Player Awareness updates only so often, no matter the framerate.
			float ticks = ConsumeAwarenessTicks();
			if (ticks <= 0f)
			{
				return;
			}

			// Lose Player at a slower rate while chasing.
			float losesPlayerRate = State == SentryState.Chasing ? ChasingLosesPlayerRate : LosesPlayerRate;
			UpdateSuspicionPercentage(ticks, SeesPlayerRate, losesPlayerRate);

			if (State == SentryState.Chasing && SuspicionPercentage < LosePlayerThreshold)
			{
				AudioManager.Instance.StopSound(SoundNames.Alarm);
				State = SentryState.Unaware;
				HandlePlayerLost();
			}

			if (State == SentryState.Unaware && SuspicionPercentage >= 1f)
			{
				AudioManager.Instance.PlaySound(SoundNames.Alarm);
				HandlePlayerSpotted();
				State = SentryState.Chasing;
			}
		}

		// Handle Player spotted.
		private void HandlePlayerSpotted()
		{
			// Alert all other Guards on the floor.
			for (int fellowGuardIndex = 0; fellowGuardIndex < _fellowGuards.Length; ++fellowGuardIndex)
			{
				_fellowGuards[fellowGuardIndex].PlayerSeenByOther();
			}
		}

		// Handle Player Lost.
		private void HandlePlayerLost()
		{
			if (Collider.IsTouching(NextStop.GetComponent<BoxCollider2D>()))
			{
				NextStop.GetComponent<SentryStop>().ForceUpdate();
			}
		}

		#endregion

		#region Alerted Functions

		//Chases the player around.
		private void ChasePlayer()
		{
			_idling = false;
			MoveTowardsX(PlayerController.transform.position, ChaseSpeed);
		}

		// Fly towards the target, but only horizontally, keeping the current height.
		private void MoveTowardsX(Vector2 targetPosition, float speed)
		{
			float newXPosition = Vector2.MoveTowards(transform.position, targetPosition, speed * Time.deltaTime).x;
			transform.position = new Vector2(newXPosition, transform.position.y);
		}

		#endregion

		#region Player Ability Functions

		protected override void OnForceFieldImpact(float impactVelocity)
		{
			if (impactVelocity >= ForceFieldDisableVelocity)
			{
				TakeHit(InstantKillDamage);
			}
		}

		// A blast stuns a Sentry in place rather than launching it.
		public override bool Launch(Vector2 velocity, Vector2 blastPosition)
		{
			if (Dead || IsInStasis)
			{
				return false;
			}

			Daze(BlastStunTime);
			return true;
		}

		protected override void OnDazeStarted()
		{
			_spriteRenderer.sprite = DisabledSprite;
		}

		protected override void OnDazeEnded()
		{
			if (State != SentryState.Disabled)
			{
				_spriteRenderer.sprite = State == SentryState.Chasing ? ChasingSprite : UnawareSprite;
			}
		}

		// Sentries don't drift on their own, so stop them once the force field lets go.
		protected override void ReleaseFromForceField()
		{
			base.ReleaseFromForceField();
			RigidBody.linearVelocity = Vector2.zero;
		}

		#endregion

		#region Event Functions

		// Sentries can't be healed.
		public override void Heal(float heals)
		{
		}

		// Handle unique assets on Sentry Death.
		protected override void Die()
		{
			base.Die();

			State = SentryState.Disabled;
		}

		//Calls when the player dies.
		protected override void OnPlayerDeath()
		{
			base.OnPlayerDeath();
			State = SentryState.Unaware;
		}

		protected override void OnIncapacitated()
		{
			RigidBody.linearVelocity = Vector2.zero;
			RigidBody.gravityScale = 1f;
			_spriteRenderer.sprite = DisabledSprite;
		}

		protected override void OnRevived()
		{
			_spriteRenderer.color = Color.white;
		}

		#endregion

		#region Quick Save Functions

		public override void QuickSave()
		{
			base.QuickSave();

			_savedState = State;
		}

		public override void QuickLoad()
		{
			base.QuickLoad();

			State = _savedState;
			if (State != SentryState.Disabled)
			{
				Revive();
			}
		}

		#endregion
	}
}

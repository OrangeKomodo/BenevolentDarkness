using DamageSystem;
using GameManager;
using UnityEngine;

namespace AI.Guard
{
	public class Guard : Enemy
	{
		public enum GuardState
		{
			Unaware,
			Suspicious,
			Chasing,
			Alerted,
			Dead,
			Unconscious,
			Corrupted
		}

		public GuardState State = GuardState.Unaware;
		public GameObject GuardStopsHolder;
		public float WalkSpeed;
		public float RunSpeed;
		public bool CanMimic = true;
		public int Damage;
		public CircleCollider2D GuardVisionCircle;
		public Transform AttackPos;
		public float AttackRange;
		public float StartTimeBetweenAttack;
		public LayerMask WhatAreFriends;
		public Transform Head;

		#region Constants

		// Suspicion rates, in percent per awareness tick
		private const float SeesPlayerRate = 5f;
		private const float LosesPlayerRate = 5f;
		private const float SuspiciousLosesPlayerRate = 2.5f;
		private const float ChasingLosesPlayerRate = 1f;
		private const float SuspiciousThreshold = 0.5f;

		// Searching for the Player
		private const float GiveUpTime = 5f;
		private const float AlertedTime = 7f;
		private const int NumberOfOscillations = 3;
		private const float SearchAreaReachedDistance = 0.1f;

		// Extreme Force impact speeds (units per second)
		private const float ForceFieldKillVelocity = 30f;
		private const float ForceFieldKnockOutVelocity = 10f;

		private const float FallRaycastLengthScale = 1.25f;
		private static readonly Vector3 IncapacitatedHeadPosition = new Vector3(0f, 0.27f, 0f);

		private static readonly int SpeedHash = Animator.StringToHash("Speed");
		private static readonly int SurprisedHash = Animator.StringToHash("Surprised");
		private static readonly int AttackingHash = Animator.StringToHash("Attacking");
		private static readonly int ConfusedHash = Animator.StringToHash("Confused");
		private static readonly int CorruptedHash = Animator.StringToHash("Corrupted");
		private static readonly int CursedHash = Animator.StringToHash("Cursed");
		private static readonly int KilledHash = Animator.StringToHash("Killed");
		private static readonly int KnockedOutHash = Animator.StringToHash("KnockedOut");
		private static readonly int IncapacitatedHash = Animator.StringToHash("Incapacitated");

		#endregion

		public bool IsIncapacitated => State == GuardState.Dead || State == GuardState.Unconscious;

		protected override GameObject StopsHolder => GuardStopsHolder;

		// True when the Guard can't react to anything right now
		private bool IsDisrupted => Dead || IsInStasis || IsInForceField || State == GuardState.Corrupted;

		private Guard[] _fellowGuards;
		private Guard _closestGuard;

		private Animator _animator;
		private Vector3 _startingHeadPosition;

		private float _timeBetweenAttack;

		private bool _idling;
		private float _idleTime;
		private Vector2 _idleDirection;
		private float _idleFinishTime;
		private bool _playerInMeleeRange;

		private Vector3 _lastKnownLocation;
		private float _lastSeenTime;
		private bool _canSpot = true;

		private float _alertedEndTime;
		private bool _searchUnderway = false;
		private bool _confused = false;
		private readonly float[] _oscillationTimes = new float[NumberOfOscillations];
		private int _oscillationsOccured = 0;

		private bool _guardFound = false;
		private Vector3 _downedGuard;

		private float _savedDirection;
		private GuardState _savedState;

		#region Start and Destroy Functions

		protected override void Start()
		{
			base.Start();

			_animator = GetComponent<Animator>();
			_startingHeadPosition = Head.localPosition;
			_fellowGuards = Floor.GetComponentsInChildren<Guard>();

			_lastKnownLocation = transform.position;

			OnHit += OnGuardHit;
		}

		protected override void OnDestroy()
		{
			base.OnDestroy();

			OnHit -= OnGuardHit;
		}

		#endregion

		#region Update Functions

		private void Update()
		{
			// If the Player's dead, nothing matters.
			if (PlayerDead)
			{
				return;
			}

			// If Guard is incapacitated, have them fall down and animate. THEN, nothing matters.
			if (IsIncapacitated)
			{
				HandleIncapacitation();
				HandleFallToGround(transform.localScale.y * FallRaycastLengthScale);
				return;
			}

			// Halt the Guard in Stasis and stop any other updates.
			if (IsInStasis)
			{
				_animator.SetFloat(SpeedHash, 0f);
				return;
			}

			// If in a force field, record the fastest speed traveled and stop any other updates.
			if (UpdateForceField())
			{
				return;
			}

			// Handle Corrupted Guard Behavior and stop any other updates.
			if (State == GuardState.Corrupted)
			{
				HandleCorruptedGuard();
				return;
			}

			// If nothing else is happening to the Guard, handle normal patrol / player tracking
			PlayerAwareness();

			switch (State)
			{
				case GuardState.Unaware:
					HandleEnemyPatrol();
					break;
				case GuardState.Chasing:
					ChasePlayer();
					break;
				case GuardState.Alerted:
					SearchingForPlayer(_guardFound ? _downedGuard : _lastKnownLocation);
					break;
			}

			_animator.SetFloat(SpeedHash, CurrentVelocity);
		}

		// Handle Corrupted Guard.
		private void HandleCorruptedGuard()
		{
			// When the Guard is Corrupted (Corrupt()), the closest guard becomes the target and is searched for immediately.
			// If it's not found the Corrupted Guard is killed.
			if (_closestGuard == null)
			{
				TakeHit(InstantKillDamage);
				return;
			}

			// If the Guard that's found is not a valid target, search again.
			if (!IsValidCorruptionTarget(_closestGuard))
			{
				FindClosestGuard();
				return;
			}

			// Move to Attack closest guard.
			AttackGuard(_closestGuard);
		}

		// Handle Guard Patrol
		private void HandleEnemyPatrol()
		{
			if (!_idling)
			{
				RigidBody.linearVelocity = new Vector2(GetDirection(NextStop.position) * WalkSpeed, 0f);
				return;
			}

			if (Time.time > _idleFinishTime)
			{
				_idling = false;
				ChangeDirectionForNextStop();
			}
		}

		#endregion

		#region Idle Functions

		//Takes information from the Guard Stop once one has been reached to determine the Guard's behavior.
		public void StopReached(float idleTime, Vector2 idleDirection, Transform nextStop)
		{
			if (IsDisrupted || State == GuardState.Chasing || State == GuardState.Alerted)
			{
				return;
			}

			_idleTime = idleTime;
			_idleDirection = idleDirection;
			NextStop = nextStop;

			if (idleTime <= 0f)
			{
				ChangeDirectionForNextStop();
				return;
			}

			Idle();
		}

		// Stop the Guard in place for a set amount of time while patrolling.
		private void Idle()
		{
			_idleFinishTime = Time.time + _idleTime;
			SetFacing(_idleDirection.x);
			_idling = true;
		}

		#endregion

		#region Player Perception Functions

		// Take information from the Guard Vision and use it to determine the Guard's behavior.
		private void PlayerAwareness()
		{
			// Ensure the Player Awareness updates only so often, no matter the framerate.
			float ticks = ConsumeAwarenessTicks();
			if (ticks <= 0f)
			{
				return;
			}

			// Update Suspicion Percentage based on the Player's visibility.
			// Lose Player at a slower rate depending on the current Guard State - and not at all while Alerted.
			float losesPlayerRate = State switch
			{
				GuardState.Suspicious => SuspiciousLosesPlayerRate,
				GuardState.Chasing => ChasingLosesPlayerRate,
				GuardState.Alerted => 0f,
				_ => LosesPlayerRate
			};
			UpdateSuspicionPercentage(ticks, SeesPlayerRate, losesPlayerRate);

			// Make the Guard Unaware if the Suspicion is sufficiently low for the current Guard State.
			if (State == GuardState.Suspicious && SuspicionPercentage < SuspiciousThreshold
				|| State == GuardState.Alerted && SuspicionPercentage <= 0f)
			{
				State = GuardState.Unaware;
				_canSpot = true;
			}

			// Make the Guard Suspicious.
			if (State == GuardState.Unaware && SuspicionPercentage > SuspiciousThreshold)
			{
				State = GuardState.Suspicious;
			}

			// Make the Guard Alerted.
			if (_guardFound || State == GuardState.Chasing && !SeesPlayer)
			{
				State = GuardState.Alerted;
			}

			// Run code once to spot the Player.
			if (SuspicionPercentage >= 1f && !_guardFound && State != GuardState.Chasing)
			{
				HandlePlayerSpotted();
				State = GuardState.Chasing;
			}
		}

		// Handle Player spotted.
		private void HandlePlayerSpotted()
		{
			if (_canSpot)
			{
				// Mark Player Spotted for end-of-level recap screen.
				MoralitySystem.Instance.TimesSpotted++;
				AudioManager.Instance.PlaySound(SoundNames.GuardSurprise);
				_animator.SetTrigger(SurprisedHash);
			}

			_canSpot = false;

			// Alert all other Guards on the floor.
			for (int fellowGuardIndex = 0; fellowGuardIndex < _fellowGuards.Length; ++fellowGuardIndex)
			{
				if (_fellowGuards[fellowGuardIndex] == this)
				{
					continue;
				}

				_fellowGuards[fellowGuardIndex].PlayerSeenByOther();
			}
		}

		#endregion

		#region Alerted Functions

		// Called by the Guard Vision when the player is right in front of the Guard.
		public void SetPlayerInMeleeRange()
		{
			_playerInMeleeRange = true;

			if (IsDisrupted)
			{
				return;
			}

			if (!PlayerController.CompareTag(Tags.Player))
			{
				return;
			}

			SuspicionPercentage = 1f;
		}

		// Called by the Guard Vision when the player is no longer right in front of the Guard.
		public void SetPlayerOutOfMeleeRange()
		{
			_playerInMeleeRange = false;
		}

		// Called when another guard on the same floor has seen the player.
		public void PlayerSeenByOther()
		{
			if (IsDisrupted || State == GuardState.Unconscious)
			{
				return;
			}

			SuspicionPercentage = 1f;
			RememberPlayerPosition();
			FlipToFace(PlayerController.transform.position);
			State = GuardState.Chasing;
			AudioManager.Instance.PlaySound(SoundNames.GuardSurprise);
		}

		// Called when the guard finds an incapacitated compatriot.
		public void FoundGuard(Guard fellowGuard)
		{
			if (IsDisrupted || State == GuardState.Chasing)
			{
				return;
			}

			SuspicionPercentage = 1f;

			FlipToFace(fellowGuard.transform.position);

			_guardFound = true;
			_downedGuard = fellowGuard.transform.position;

			AudioManager.Instance.PlaySound(SoundNames.GuardSurprise);
			_animator.SetTrigger(SurprisedHash);
		}

		// Chase the player around and attack them while the player is in sight.
		private void ChasePlayer()
		{
			_idling = false;
			if (SeesPlayer)
			{
				RememberPlayerPosition();
			}

			if (!_playerInMeleeRange)
			{
				RigidBody.linearVelocity = new Vector2(GetDirection(PlayerController.transform.position) * RunSpeed, 0f);
				return;
			}

			if (_timeBetweenAttack > 0f)
			{
				_timeBetweenAttack -= Time.deltaTime;
				return;
			}

			Collider2D[] enemiesToDamage = Physics2D.OverlapCircleAll(AttackPos.position, AttackRange, WhatAreEnemies);
			if (enemiesToDamage.Length == 0)
			{
				return;
			}

			LivingEntity target = enemiesToDamage[0].GetComponent<LivingEntity>();
			if (target == null)
			{
				return;
			}

			target.TakeHit(Damage);
			_timeBetweenAttack = StartTimeBetweenAttack;
			AudioManager.Instance.PlaySound(SoundNames.Swipe);
			_animator.SetTrigger(AttackingHash);
		}

		// Search for the player. Works while the guard is aware that the player is around, but can't see them currently.
		private void SearchingForPlayer(Vector3 searchArea)
		{
			// Running toward Search Area
			if (_guardFound && Vector2.Distance(transform.position, searchArea) > SearchAreaReachedDistance
				|| Time.time < _lastSeenTime + GiveUpTime)
			{
				RigidBody.linearVelocity = new Vector2(GetDirection(searchArea) * RunSpeed, 0f);
				_alertedEndTime = Time.time + AlertedTime;
				return;
			}

			// Conducting Search / Displaying Confusion
			if (_alertedEndTime >= Time.time)
			{
				if (!_searchUnderway)
				{
					_guardFound = false;
					_searchUnderway = true;
					for (int oscillationIndex = 0; oscillationIndex < NumberOfOscillations; oscillationIndex++)
					{
						_oscillationTimes[oscillationIndex] = Time.time + AlertedTime / NumberOfOscillations * (oscillationIndex + 1);
					}

					return;
				}

				// Confusion period where the Guard stays in place but looks back and forth.
				// If the guard doesn't see the player after so many seconds, it returns to patrol.
				if (!_confused)
				{
					_animator.SetTrigger(ConfusedHash);
					_confused = true;
				}

				if (_oscillationsOccured < NumberOfOscillations && Time.time > _oscillationTimes[_oscillationsOccured])
				{
					SetFacing(-transform.localScale.x);
					_oscillationsOccured++;
				}

				return;
			}

			// Return to regular patrol but remain Suspicious.
			ResetSearch();
			State = GuardState.Suspicious;

			if (Collider.IsTouching(NextStop.GetComponent<BoxCollider2D>()))
			{
				NextStop.GetComponent<GuardStop>().ForceUpdate();
				return;
			}

			ChangeDirectionForNextStop();
		}

		private void ResetSearch()
		{
			_searchUnderway = false;
			_confused = false;
			_oscillationsOccured = 0;
		}

		// Seek and attack the closest Guard while corrupted.
		private void AttackGuard(Guard fellowGuard)
		{
			if (Dead || IsInStasis || IsInForceField)
			{
				return;
			}

			if (!GuardVisionCircle.IsTouching(fellowGuard.Collider))
			{
				RigidBody.linearVelocity = new Vector2(GetDirection(fellowGuard.transform.position) * RunSpeed, 0f);
				FlipToFace(fellowGuard.transform.position);

				return;
			}

			if (_timeBetweenAttack > 0f)
			{
				_timeBetweenAttack -= Time.deltaTime;
				return;
			}

			Collider2D[] friendsToDamage = Physics2D.OverlapCircleAll(AttackPos.position, AttackRange, WhatAreFriends);
			for (int fellowGuardIndex = 0; fellowGuardIndex < friendsToDamage.Length; ++fellowGuardIndex)
			{
				Collider2D friendToDamage = friendsToDamage[fellowGuardIndex];

				if (friendToDamage.transform == transform || !friendToDamage.name.Equals(ObjectNames.GuardActual))
				{
					continue;
				}

				Guard friendGuard = friendToDamage.GetComponent<Guard>();
				if (friendGuard != null)
				{
					friendGuard.TakeHit(InstantKillDamage);
				}
			}

			AudioManager.Instance.PlaySound(SoundNames.Swipe);
			_animator.SetTrigger(AttackingHash);
			_timeBetweenAttack = StartTimeBetweenAttack;
		}

		#endregion

		#region Player Ability Functions

		// Called if the Guard is in a Stasis Bubble.
		public override void InStasis(bool inStasis)
		{
			base.InStasis(inStasis);
			_animator.speed = inStasis ? 0f : 1f;
		}

		// Called when the Guard is corrupted by the Traitor ability.
		public void Corrupt()
		{
			FindClosestGuard();

			_animator.SetBool(CorruptedHash, true);
			_animator.SetTrigger(CursedHash);

			State = GuardState.Corrupted;
			SuspicionSpriteMask.parent.gameObject.SetActive(false);
		}

		// Find the closest Guard to attack.
		private void FindClosestGuard()
		{
			_closestGuard = null;
			float closestGuardDistance = Mathf.Infinity;

			for (int fellowGuardIndex = 0; fellowGuardIndex < _fellowGuards.Length; ++fellowGuardIndex)
			{
				Guard fellowGuard = _fellowGuards[fellowGuardIndex];

				if (fellowGuard == this || !IsValidCorruptionTarget(fellowGuard))
				{
					continue;
				}

				float currentDistance = Vector2.Distance(transform.position, fellowGuard.transform.position);
				if (currentDistance > closestGuardDistance)
				{
					continue;
				}

				_closestGuard = fellowGuard;
				closestGuardDistance = currentDistance;
			}
		}

		private static bool IsValidCorruptionTarget(Guard guard)
		{
			return guard.State != GuardState.Corrupted && !guard.IsIncapacitated;
		}

		// Knock out the guard if going fast enough when a stop is hit, kill them if going even faster.
		protected override void OnForceFieldImpact(float impactVelocity)
		{
			if (impactVelocity >= ForceFieldKillVelocity)
			{
				TakeHit(InstantKillDamage);
				return;
			}

			if (impactVelocity >= ForceFieldKnockOutVelocity)
			{
				OnGuardUnconscious();
			}
		}

		#endregion

		#region Event Functions

		// Set the Guard State to Alerted when it's been hit.
		private void OnGuardHit(float timeHit, float startingHealth, float currentHealth)
		{
			if (IsDisrupted || currentHealth <= 0f)
			{
				return;
			}

			AudioManager.Instance.PlaySound(SoundNames.GuardHurt);
			SuspicionPercentage = 1f;
			FlipToFace(PlayerController.transform.position);
			State = GuardState.Alerted;
		}

		// Handle unique assets on Guard Death.
		protected override void Die()
		{
			base.Die();

			if (State == GuardState.Corrupted)
			{
				AudioManager.Instance.PlaySound(SoundNames.CorruptedGuardDeath);
			}

			_animator.speed = 1f;
			_animator.SetTrigger(KilledHash);
			_animator.SetBool(IncapacitatedHash, true);

			State = GuardState.Dead;

			MoralitySystem.Instance.EnemiesKilled++;
		}

		// Called when the guard is knocked unconscious.
		public void OnGuardUnconscious()
		{
			_animator.speed = 1f;
			_animator.SetTrigger(KnockedOutHash);
			_animator.SetBool(IncapacitatedHash, true);

			State = GuardState.Unconscious;
		}

		// Called when the player dies.
		protected override void OnPlayerDeath()
		{
			base.OnPlayerDeath();
			State = GuardState.Unaware;
		}

		protected override void OnIncapacitated()
		{
			Head.localPosition = IncapacitatedHeadPosition;
		}

		protected override void OnRevived()
		{
			Head.localPosition = _startingHeadPosition;
		}

		#endregion

		#region Collision Functions

		// Handle the Guard hitting a non-trigger collider.
		protected override void OnCollisionEnter2D(Collision2D collision)
		{
			// If in Force Field, check to see if what was hit was a Wall or Platform.
			if (IsInForceField)
			{
				base.OnCollisionEnter2D(collision);
				return;
			}

			if (Dead || IsInStasis || State == GuardState.Unconscious || State == GuardState.Corrupted)
			{
				return;
			}

			// Set to Alerted if the Guard runs into the Player.
			if (collision.collider.CompareTag(Tags.Player) && !PlayerController.InShadowSink)
			{
				SuspicionPercentage = 1f;
				State = GuardState.Alerted;
				RememberPlayerPosition();
				FlipToFace(PlayerController.transform.position);
			}
		}

		#endregion

		#region Helper Functions

		private void RememberPlayerPosition()
		{
			_lastKnownLocation = PlayerController.transform.position;
			_lastSeenTime = Time.time;
		}

		//Flips the direction of the Guard while patrolling to look at the next stop.
		private void ChangeDirectionForNextStop() => FlipToFace(NextStop.position);

		//Flips the direction of the Guard to face a given target.
		private void FlipToFace(Vector2 targetPosition) => SetFacing(GetDirection(targetPosition));

		//Returns a 1 or a -1 depending on where the target is in respect to the object on the x-axis.
		private float GetDirection(Vector2 targetPosition) => targetPosition.x - transform.position.x >= 0f ? 1f : -1f;

		//Faces the Guard right for a positive direction (or zero) and left for a negative one.
		private void SetFacing(float direction)
		{
			float facing = direction >= 0f ? 1f : -1f;
			float localScale = Mathf.Abs(transform.localScale.x);
			transform.localScale = new Vector2(localScale * facing, transform.localScale.y);
		}

		#endregion

		#region Quick Save Functions

		public override void QuickSave()
		{
			base.QuickSave();

			_savedDirection = transform.localScale.x;
			_savedState = State;
		}

		public override void QuickLoad()
		{
			base.QuickLoad();

			transform.localScale = new Vector3(_savedDirection, transform.localScale.y, transform.localScale.z);
			State = _savedState;
			_guardFound = false;
			ResetSearch();

			_animator.SetBool(IncapacitatedHash, IsIncapacitated);
			if (IsIncapacitated)
			{
				return;
			}

			Revive();
			_animator.speed = IsInStasis ? 0f : 1f;
			_animator.SetBool(CorruptedHash, State == GuardState.Corrupted);
			SuspicionSpriteMask.parent.gameObject.SetActive(State != GuardState.Corrupted);
		}

		#endregion
	}
}

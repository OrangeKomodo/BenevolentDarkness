using DamageSystem;
using GameManager;
using Items;
using Player;
using UnityEngine;

namespace AI
{
	// Behavior shared by Guards and Sentries: player perception, stasis, being displaced (pushed by an Extreme Force field
	// or launched by a grenade blast), being dazed, being incapacitated (falling to the ground) and the common parts of the quick save.
	public abstract class Enemy : LivingEntity
	{
		public Transform NextStop;
		[Range(0, 1)]
		public float SuspicionPercentage = 0f;
		public bool SeesPlayer = false;
		public LayerMask WhatAreEnemies;
		public LayerMask WhatIsGround;
		public LayerMask WhatIsWall;
		public SuspicionMeter SuspicionMeter;

		// Suspicion is processed in fixed-size "ticks" so the rates below are per tick, not per frame.
		private const float PlayerAwarenessUpdateTime = 0.02f;
		// Cap on how many ticks a single (slow) frame can catch up on.
		private const float MaxAwarenessTicksPerUpdate = 3f;
		// Below this speed an Enemy that has left an Extreme Force field is released back to its normal behavior.
		private const float ForceFieldReleaseVelocity = 0.5f;

		// A launched Enemy can't land before this long in the air, and is put down regardless after the maximum.
		private const float MinimumLaunchAirTime = 0.25f;
		private const float MaximumLaunchAirTime = 6f;
		// A launched Enemy has landed once it's on the ground and has (nearly) stopped falling.
		private const float LandedVerticalVelocity = 0.1f;
		private const float GroundCheckPadding = 0.1f;

		private struct EnemyQuickSave
		{
			public Vector2 Position;
			public Transform NextStop;
			public float Health;
			public float SuspicionPercentage;
		}

		public Rigidbody2D RigidBody { get; private set; }
		public BoxCollider2D Collider { get; private set; }

		// True while the Enemy is staggered (by a blast or smoke): it stands still, can't see and its Suspicion is frozen
		public bool IsDazed => Time.time < _dazedUntil;
		// True while a grenade blast has thrown the Enemy into the air
		public bool IsLaunched { get; private set; }

		protected PlayerController PlayerController { get; private set; }
		protected Transform Floor { get; private set; }

		protected bool PlayerDead { get; private set; }
		protected bool IsInStasis { get; private set; }
		protected bool IsInForceField { get; private set; }
		// True while something is moving the Enemy around against its will
		protected bool IsDisplaced => IsInForceField || IsLaunched;
		protected float CurrentVelocity => Mathf.Abs(RigidBody.linearVelocity.x);

		// The GameObject holding this Enemy's patrol stops (disabled while incapacitated)
		protected abstract GameObject StopsHolder { get; }

		// How the suspicion meter over the Enemy's head should read right now
		protected abstract SuspicionMeter.Alert MeterAlert { get; }

		private EnemyQuickSave _quickSave;

		private bool _playerIsHiding = false;
		private float _playerVisibilityFactor = 0f;
		private float _nextPlayerAwarenessUpdate;
		private float _lastPlayerAwarenessUpdate = -1f;

		// The trigger of the Extreme Force field that has hold of the Enemy (it's destroyed when the spell expires)
		private Collider2D _forceField;
		private float _maxRecordedForceFieldVelocity;

		// Where the blast that launched the Enemy went off, where the Enemy was standing at the time, and when
		private Vector2 _blastPosition;
		private Vector2 _launchOrigin;
		private float _launchTime;
		private bool _launchEnteredHazard;

		private float _dazedUntil = -1f;
		private bool _dazeEndPending = false;

		private bool _incapacitationManaged = false;
		private bool _groundReached = false;
		private float _startingGravityScale;
		private RigidbodyConstraints2D _startingConstraints;

		#region Start and Destroy Functions

		protected override void Start()
		{
			base.Start();

			PlayerController = GameObject.FindGameObjectWithTag(Tags.Player).GetComponent<PlayerController>();
			RigidBody = GetComponent<Rigidbody2D>();
			Collider = GetComponent<BoxCollider2D>();
			Floor = transform.parent.parent;

			_startingGravityScale = RigidBody.gravityScale;
			_startingConstraints = RigidBody.constraints;

			PlayerController.OnDeath += OnPlayerDeath;
		}

		protected virtual void OnDestroy()
		{
			if (PlayerController != null)
			{
				PlayerController.OnDeath -= OnPlayerDeath;
			}
		}

		// The meter is drawn after the Enemy has finished thinking for the frame
		protected virtual void LateUpdate()
		{
			if (SuspicionMeter != null)
			{
				SuspicionMeter.Show(SuspicionPercentage, MeterAlert);
			}
		}

		#endregion

		#region Player Perception Functions

		// Called by the Enemy's Vision when it sees the player.
		public void CheckSeesPlayer(float playerVisibilityFactor)
		{
			if (_playerIsHiding || IsDazed)
			{
				return;
			}

			_playerVisibilityFactor = playerVisibilityFactor;
			SeesPlayer = true;
		}

		// Called by the Enemy's Vision when it no longer sees the player.
		public void LostPlayer()
		{
			SeesPlayer = false;
		}

		// Called when the player has entered a natural hiding place to force the Enemy to lose them.
		public void PlayerHiding(bool playerIsHiding)
		{
			_playerIsHiding = playerIsHiding;
			LostPlayer();
		}

		// Returns how many awareness ticks have passed since the last update, or 0 if it isn't time to update yet.
		// This keeps the suspicion rates the same no matter the framerate.
		protected float ConsumeAwarenessTicks()
		{
			if (Time.time < _nextPlayerAwarenessUpdate)
			{
				return 0f;
			}

			float ticks = 1f;
			if (_lastPlayerAwarenessUpdate >= 0f)
			{
				ticks = Mathf.Min((Time.time - _lastPlayerAwarenessUpdate) / PlayerAwarenessUpdateTime, MaxAwarenessTicksPerUpdate);
			}

			_lastPlayerAwarenessUpdate = Time.time;
			_nextPlayerAwarenessUpdate = Time.time + PlayerAwarenessUpdateTime;

			return ticks;
		}

		// Update Suspicion Percentage based on Player visibility and the given sees/loses player rates (percent per tick).
		protected void UpdateSuspicionPercentage(float ticks, float seesPlayerRate, float losesPlayerRate)
		{
			if (SeesPlayer && SuspicionPercentage < 1f)
			{
				SuspicionPercentage += _playerVisibilityFactor * seesPlayerRate / 100f * ticks;
			}
			else if (!SeesPlayer && SuspicionPercentage > 0f)
			{
				SuspicionPercentage -= losesPlayerRate / 100f * ticks;
			}

			SuspicionPercentage = Mathf.Clamp01(SuspicionPercentage);
		}

		// Called when the player dies.
		protected virtual void OnPlayerDeath()
		{
			PlayerDead = true;
			SuspicionPercentage = 0f;
		}

		#endregion

		#region Patrol Functions

		// Holds the Enemy forcibly when it's reached its boundary.
		// Extreme Force may push Enemies past their patrol, but a blast only throws them around inside it.
		public void ConstrainEnemy(Vector3 constraintPosition)
		{
			if (IsInForceField)
			{
				return;
			}

			transform.position = constraintPosition;
		}

		#endregion

		#region Player Ability Functions

		// Called if the Enemy is in a Stasis Bubble.
		public virtual void InStasis(bool inStasis)
		{
			IsInStasis = inStasis;
		}

		// Called from Update while the Enemy is displaced. Returns false once it's free to act normally again.
		protected bool UpdateDisplacement()
		{
			return IsLaunched ? UpdateLaunch() : UpdateForceField();
		}

		// While caught by an Extreme Force field, record the fastest speed traveled.
		// Returns false once the field has been left (or has expired) and the Enemy has slowed down again.
		private bool UpdateForceField()
		{
			if (!IsInForceField)
			{
				return false;
			}

			_maxRecordedForceFieldVelocity = Mathf.Max(CurrentVelocity, _maxRecordedForceFieldVelocity);

			bool stillInField = _forceField != null && _forceField.enabled && Collider.IsTouching(_forceField);
			if (!stillInField && CurrentVelocity < ForceFieldReleaseVelocity)
			{
				ReleaseFromForceField();
				return false;
			}

			return true;
		}

		protected virtual void ReleaseFromForceField()
		{
			IsInForceField = false;
			_forceField = null;
			_maxRecordedForceFieldVelocity = 0f;
		}

		// Called when the Enemy hits a Wall or Platform while being pushed by an Extreme Force field.
		protected abstract void OnForceFieldImpact(float impactVelocity);

		// Called by a grenade blast. Throws the Enemy with the given velocity. Being launched never hurts:
		// there's no impact damage, no fall damage and no hazard that can kill a launched Enemy.
		// Returns whether the blast affected the Enemy at all.
		public virtual bool Launch(Vector2 velocity, Vector2 blastPosition)
		{
			if (Dead || IsInStasis || RigidBody == null)
			{
				return false;
			}

			if (IsInForceField)
			{
				ReleaseFromForceField();
			}

			IsLaunched = true;
			_blastPosition = blastPosition;
			_launchOrigin = transform.position;
			_launchTime = Time.time;
			_launchEnteredHazard = false;

			RigidBody.linearVelocity = velocity;
			LostPlayer();

			return true;
		}

		// While launched, wait for the Enemy to come back down. Returns false once it has landed.
		private bool UpdateLaunch()
		{
			float airTime = Time.time - _launchTime;
			bool landed = airTime >= MinimumLaunchAirTime && RigidBody.linearVelocity.y <= LandedVerticalVelocity && IsGrounded();

			if (!landed && airTime < MaximumLaunchAirTime)
			{
				return true;
			}

			Land();
			return false;
		}

		private void Land()
		{
			IsLaunched = false;
			RigidBody.linearVelocity = Vector2.zero;

			// Death and Falling Areas only ever hurt the Player, so an Enemy that comes down in one is unharmed.
			// So that it isn't stranded in a pit, put it back where the blast caught it.
			if (_launchEnteredHazard)
			{
				transform.position = _launchOrigin;
				_launchEnteredHazard = false;
			}

			OnLanded(_blastPosition);
		}

		// Overridable function for what an Enemy does once it's back on its feet after a blast.
		protected virtual void OnLanded(Vector2 blastPosition) { }

		private bool IsGrounded()
		{
			Bounds bounds = Collider.bounds;
			float distance = bounds.extents.y + GroundCheckPadding;
			return Physics2D.Raycast(bounds.center, Vector2.down, distance, WhatIsGround);
		}

		// Stagger the Enemy for at least the given time (a blast, or standing in smoke).
		// It stands still, can't see the Player and its Suspicion is frozen until the daze wears off.
		public void Daze(float duration)
		{
			if (!CanBeDazed)
			{
				return;
			}

			bool wasDazed = IsDazed;
			_dazedUntil = Mathf.Max(_dazedUntil, Time.time + duration);
			_dazeEndPending = true;
			LostPlayer();

			if (!wasDazed)
			{
				OnDazeStarted();
			}
		}

		// Called from Update. Returns true while the Enemy is dazed, and lets it know (once) when the daze wears off.
		protected bool UpdateDaze()
		{
			if (IsDazed)
			{
				return true;
			}

			if (_dazeEndPending)
			{
				_dazeEndPending = false;
				OnDazeEnded();
			}

			return false;
		}

		// Whether anything can stagger the Enemy right now
		protected virtual bool CanBeDazed => !Dead;

		// Overridable functions for unique behavior when a daze begins and ends.
		protected virtual void OnDazeStarted() { }
		protected virtual void OnDazeEnded() { }

		#endregion

		#region Incapacitation Functions

		// Run once to functionally kill the Enemy.
		protected void HandleIncapacitation()
		{
			if (_incapacitationManaged)
			{
				return;
			}

			SuspicionPercentage = 0f;
			Collider.isTrigger = true;
			SetChildrenActive(false);
			OnIncapacitated();

			_incapacitationManaged = true;
		}

		// Overridable function for unique assets when incapacitated.
		protected virtual void OnIncapacitated() { }

		// Let the Enemy fall until a downward facing raycast hits the ground. Then stop movement.
		protected void HandleFallToGround(float distanceToGround)
		{
			if (_groundReached)
			{
				return;
			}

			Debug.DrawRay(transform.position, Vector2.down * distanceToGround, Color.green);
			if (Physics2D.Raycast(transform.position, Vector2.down, distanceToGround, WhatIsGround))
			{
				RigidBody.gravityScale = 0f;
				RigidBody.linearVelocity = Vector2.zero;
				RigidBody.constraints = RigidbodyConstraints2D.FreezePositionX | RigidbodyConstraints2D.FreezePositionY;

				_groundReached = true;
			}
		}

		// Undo everything done while incapacitated (used when Quick Loading to a point before the Enemy went down).
		protected void Revive()
		{
			Dead = false;

			if (!_incapacitationManaged)
			{
				return;
			}

			Collider.isTrigger = false;
			SetChildrenActive(true);
			RigidBody.gravityScale = _startingGravityScale;
			RigidBody.constraints = _startingConstraints;
			OnRevived();

			_incapacitationManaged = false;
			_groundReached = false;
		}

		// Overridable function for unique assets when revived.
		protected virtual void OnRevived() { }

		private void SetChildrenActive(bool active)
		{
			for (int childObjectIndex = 0; childObjectIndex < transform.childCount; ++childObjectIndex)
			{
				transform.GetChild(childObjectIndex).gameObject.SetActive(active);
			}

			StopsHolder.SetActive(active);
		}

		#endregion

		#region Collision Functions

		// Handle the Enemy hitting a non-trigger collider.
		protected virtual void OnCollisionEnter2D(Collision2D collision)
		{
			// Only Extreme Force slams hurt; landing from a blast never does
			if (!IsInForceField)
			{
				return;
			}

			// If in Force Field, check to see if what was hit was a Wall or Platform.
			if (!Layers.IsInMask(collision.gameObject.layer, WhatIsGround | WhatIsWall))
			{
				return;
			}

			OnForceFieldImpact(_maxRecordedForceFieldVelocity);
		}

		// Handle the Enemy hitting a trigger collider.
		protected virtual void OnTriggerEnter2D(Collider2D otherCollider)
		{
			if (otherCollider.name.Contains(ObjectNames.ExtremeForce))
			{
				IsInForceField = true;
				_forceField = otherCollider;
				return;
			}

			if (IsLaunched)
			{
				TriggerArea triggerArea = otherCollider.GetComponent<TriggerArea>();
				if (triggerArea != null && triggerArea.IsHazard)
				{
					_launchEnteredHazard = true;
				}
			}
		}

		#endregion

		#region Quick Save Functions

		public virtual void QuickSave()
		{
			_quickSave.Position = transform.position;
			_quickSave.NextStop = NextStop;
			_quickSave.Health = Health;
			_quickSave.SuspicionPercentage = SuspicionPercentage;
		}

		public virtual void QuickLoad()
		{
			transform.position = _quickSave.Position;
			NextStop = _quickSave.NextStop;
			Health = _quickSave.Health;
			SuspicionPercentage = _quickSave.SuspicionPercentage;
			PlayerDead = false;

			if (IsInForceField)
			{
				ReleaseFromForceField();
			}

			IsLaunched = false;
			_launchEnteredHazard = false;
			_dazedUntil = -1f;
			_dazeEndPending = false;

			if (RigidBody != null)
			{
				RigidBody.linearVelocity = Vector2.zero;
			}
		}

		#endregion
	}
}

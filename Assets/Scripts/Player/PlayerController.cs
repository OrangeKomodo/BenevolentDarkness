using System;
using System.Collections.Generic;
using AI;
using DamageSystem;
using Gadgets;
using GameManager;
using Items;
using Spells;
using UI;
using UnityEngine;
using UnityEngine.UI;
using UnityStandardAssets._2D;

namespace Player
{
	public class PlayerController : LivingEntity
	{
		[Serializable]
		private struct PlayerQuickSave {

			public Vector2 Position;
			public float Direction;
			public float Health;
			public int Mana;
			public bool Frozen;
			public SpellCasting.SpellNames Spell;
			public List<string> Inventory;
		}

		public SpellCasting Spellcaster;
		public CameraController CameraController;
		public PlatformerCharacter2D PlatformerCharacter;
		public SpriteRenderer PlayerSprite;
		public Rigidbody2D Rigidbody;
		public Animator Animator;

		public float BaseVisibilityFactor = 0.1f;
		[Range(0, 1)]
		public float VisibilityFactor = 0.1f;
		public float RawVisibilityFactor = 0.1f;
		public float LightTotals = 0f;
		public bool InShadowSink = false;
		public bool DisguisedAsGuard = false;
		public bool CanAttack = true;
		public bool IsSeen = false;
		// True while the Player stands inside a smoke cloud, where no Enemy can see them
		public bool InSmoke { get; private set; }
		public Image HealthBar;
		public PlatformEffector2D[] AffectedPlatforms;
		public Transform EnemiesHolder;
		public Transform Canvas;

		[HideInInspector] public List<string> Inventory = new List<string>();

		private List<LightArea> _lights = new List<LightArea>();
		private List<Item> _items = new List<Item>();

		// Index 0 is the Player's collision mask normally, index 1 is the one used while hiding
		public LayerMask[] HidingPlaceLayerMasks;

		#region Constants

		private const int NormalCollisionMaskIndex = 0;
		private const int HidingCollisionMaskIndex = 1;

		private const int NormalSortingOrder = 2;
		private const int ShadowSinkSortingOrder = 0;
		private const int HidingPlaceSortingOrder = -7;

		private const float HealthRegenTime = 3f;
		private const float HealthRegenTick = 0.5f;
		private const float HealthRegenPerTick = 2f;

		private const float DeathScreenDelay = 2f;
		private const float LightVisibilityDivisor = 50f;
		private const float DropThroughPlatformThreshold = -0.5f;
		private const float FallingStoppedVelocity = 0.05f;

		private static readonly int UseHash = Animator.StringToHash("Use");
		private static readonly int AttackingHash = Animator.StringToHash("Attacking");
		private static readonly int AttackTypeHash = Animator.StringToHash("Attack Type");
		private static readonly int UnderTableHash = Animator.StringToHash("Under Table");
		private static readonly int DisguisedHash = Animator.StringToHash("Disguised");
		private static readonly int MimicUsedHash = Animator.StringToHash("Mimic Used");
		private static readonly int DiesHash = Animator.StringToHash("Dies");
		private static readonly int DeadHash = Animator.StringToHash("Dead");

		#endregion

		private PlayerQuickSave _playerQuickSave;

		private Enemy[] _enemies;
		private GadgetThrower _gadgetThrower;

		private float _healthRegenBegin;

		private bool _canUse = false;
		private bool _falling = false;
		private bool _usingHidingCollisionMask = false;

		private float _timeOfDeath = 0f;
		private bool _deathScreenLoaded = false;

		#region Start and Destroy Functions

		protected override void Start()
		{
			base.Start();

			_playerQuickSave = new PlayerQuickSave
			{
				Inventory = new List<string>()
			};

			_enemies = EnemiesHolder.GetComponentsInChildren<Enemy>();
			_gadgetThrower = GetComponent<GadgetThrower>();

			Cursor.lockState = CursorLockMode.Locked;
			Cursor.visible = false;

			OnHit += OnPlayerHit;
		}

		private void OnDestroy()
		{
			OnHit -= OnPlayerHit;

			// The collision matrix is global, so don't leave it in the hiding state when the level unloads
			if (_usingHidingCollisionMask)
			{
				SetHidingCollisionMask(false);
			}
		}

		#endregion

		#region Update Functions

		private void Update()
		{
			if (Dead)
			{
				HandleDeathScreen();
				return;
			}

			UpdateVisibility();
			HandleHealthRegen();
			HandleItems();
			HandleDropThroughPlatforms();

			// The Player dies once they come to a stop after falling into a Falling Area
			if (_falling && Mathf.Abs(Rigidbody.linearVelocity.y) < FallingStoppedVelocity)
			{
				TakeHit(InstantKillDamage);
			}

			UpdatePlayerSeenStatus();
		}

		// Show the Mission Failed screen a little while after dying
		private void HandleDeathScreen()
		{
			if (_deathScreenLoaded || Time.time < _timeOfDeath + DeathScreenDelay)
			{
				return;
			}

			if (!InputManager.UsingGamepad)
			{
				Cursor.lockState = CursorLockMode.None;
				Cursor.visible = true;
			}

			MoralitySystem.Instance.FailureCauseIndex = 0;

			MenuSwitcher.Instance.LoadMenu(MenuIndexes.MissionFailed);
			_deathScreenLoaded = true;
		}

		// The Player is more visible the closer they are to any lights they're standing in
		private void UpdateVisibility()
		{
			LightTotals = 0f;
			for (int lightIndex = 0; lightIndex < _lights.Count; lightIndex++)
			{
				float radius = _lights[lightIndex].Collider2D.radius;
				float distance = Vector2.Distance(transform.position, _lights[lightIndex].transform.position);
				LightTotals += radius * (radius - distance) / LightVisibilityDivisor;
			}

			RawVisibilityFactor = BaseVisibilityFactor + LightTotals;

			InSmoke = SmokeCloud.Contains(transform.position);
			VisibilityFactor = Spellcaster.Hidden || InSmoke ? 0f : RawVisibilityFactor;
		}

		private void HandleHealthRegen()
		{
			if (Health >= StartingHealth || _healthRegenBegin > Time.time)
			{
				return;
			}

			Heal(HealthRegenPerTick);
			UpdateHealthBar();
			_healthRegenBegin = Time.time + HealthRegenTick;
		}

		// Show the Use icon while next to an Item, and interact with it when Use is pressed
		private void HandleItems()
		{
			if (_items.Count == 0)
			{
				if (_canUse)
				{
					InGameManagement.Instance.LoadUseIcon(false);
					_canUse = false;
				}

				return;
			}

			if (!_canUse)
			{
				InGameManagement.Instance.LoadUseIcon(true);
				_canUse = true;
			}

			if (!Input.GetButtonDown("Use"))
			{
				return;
			}

			if (!DisguisedAsGuard)
			{
				Animator.SetTrigger(UseHash);
			}

			Item currentItem = _items[0];
			if (currentItem is MissionItem missionItem)
			{
				missionItem.Interact();
				Inventory.Add(missionItem.ItemName);
				missionItem.gameObject.SetActive(false);
			}
			else if (currentItem is HidingPlace hidingPlace)
			{
				if (!DisguisedAsGuard)
				{
					hidingPlace.Interact();
				}
			}
			else
			{
				currentItem.Interact();
			}
		}

		// Holding down lets the Player drop through one-way platforms
		private void HandleDropThroughPlatforms()
		{
			float rotationalOffset = Input.GetAxis("Vertical") < DropThroughPlatformThreshold ? 180f : 0f;
			int affectedPlatformsLayer = Layers.AffectedPlatforms;

			for (int platformIndex = 0; platformIndex < AffectedPlatforms.Length; platformIndex++)
			{
				if (AffectedPlatforms[platformIndex].gameObject.layer == affectedPlatformsLayer)
				{
					AffectedPlatforms[platformIndex].rotationalOffset = rotationalOffset;
				}
			}
		}

		// The Player is seen once any enemy is fully suspicious. Being seen breaks the Mimic disguise.
		private void UpdatePlayerSeenStatus()
		{
			IsSeen = false;
			for (int enemyIndex = 0; enemyIndex < _enemies.Length; enemyIndex++)
			{
				if (_enemies[enemyIndex].SuspicionPercentage >= 1f)
				{
					IsSeen = true;
					break;
				}
			}

			if (IsSeen)
			{
				Spellcaster.EndSpell(SpellCasting.SpellNames.Mimic);
			}
		}

		#endregion

		#region Public Functions

		public void PlaySound(string clipName)
		{
			AudioManager.Instance.PlaySound(clipName);
		}

		public void Flip()
		{
			PlatformerCharacter.Flip();
		}

		public void Attack(int typeOfAttack)
		{
			//0 = attack, 1 = knockout
			Spellcaster.EndSpell(Spellcaster.CurrentSpell); //WITH MIMIC THIS GOES FROM THE SPELLCASTER TO THE MIMIC PREFAB BACK TO THE PLAYER (IN-DISGUISE FUNCTION) THEN TO THE PLAYER CONTROLLER
			Animator.SetTrigger(AttackingHash);
			Animator.SetInteger(AttackTypeHash, typeOfAttack);
		}

		// Thrown gadgets reuse the reaching-out "Use" animation
		public void PlayThrowAnimation()
		{
			if (!DisguisedAsGuard)
			{
				Animator.SetTrigger(UseHash);
			}
		}

		public void ShadowSink(bool inShadowSink)
		{
			InShadowSink = inShadowSink;
			SetHidingCollisionMask(InShadowSink);
			PlayerSprite.sortingOrder = InShadowSink ? ShadowSinkSortingOrder : NormalSortingOrder;
		}

		public void IsInHidingPlace(bool isHiding)
		{
			SetHidingCollisionMask(isHiding);
			PlayerSprite.sortingOrder = isHiding ? HidingPlaceSortingOrder : NormalSortingOrder;
			Animator.SetBool(UnderTableHash, isHiding);
			Freeze(isHiding);
		}

		public void Freeze(bool freeze)
		{
			CanAttack = !freeze;
			Spellcaster.SetCanSpellcast(!freeze);
			PlatformerCharacter.Frozen = freeze;

			if (freeze)
			{
				Rigidbody.linearVelocity = Vector2.zero;
			}
		}

		public void InDisguise(bool isDisguised)
		{
			DisguisedAsGuard = isDisguised;
			PlatformerCharacter.DisguisedAsGuard = DisguisedAsGuard;
			Animator.SetBool(DisguisedHash, isDisguised);
			Animator.SetTrigger(MimicUsedHash);
		}

		public void IsFalling(bool isFalling)
		{
			_falling = isFalling;
		}

		public void LoadAttackIcons(bool load)
		{
			InGameManagement.Instance.LoadAttackIcons(load);
		}

		#endregion

		#region Helper Functions

		// Hiding (or Shadow Sinking) swaps the Player layer's collisions so enemies can pass by
		private void SetHidingCollisionMask(bool hiding)
		{
			int maskIndex = hiding ? HidingCollisionMaskIndex : NormalCollisionMaskIndex;
			if (HidingPlaceLayerMasks == null || HidingPlaceLayerMasks.Length <= maskIndex)
			{
				return;
			}

			Physics2D.SetLayerCollisionMask(Layers.Player, HidingPlaceLayerMasks[maskIndex]);
			_usingHidingCollisionMask = hiding;
		}

		private void UpdateHealthBar()
		{
			HealthBar.fillAmount = Health / StartingHealth;
		}

		#endregion

		#region Damage Functions

		private void OnPlayerHit(float timeHit, float startingHealth, float health)
		{
			PlaySound(SoundNames.PlayerHurt);
			HealthBar.fillAmount = health / startingHealth;
			_healthRegenBegin = timeHit + HealthRegenTime;
		}

		protected override void Die()
		{
			base.Die();

			PlaySound(SoundNames.PlayerDeath);
			HealthBar.fillAmount = 0f;
			Animator.SetTrigger(DiesHash);
			Animator.SetBool(DeadHash, true);
			Freeze(true);
			_canUse = false;
			CanAttack = false;
			_timeOfDeath = Time.time;
		}

		#endregion

		#region Collision Functions

		private void OnTriggerEnter2D(Collider2D otherCollider)
		{
			LightArea lightArea = otherCollider.GetComponent<LightArea>();
			Item item = otherCollider.GetComponent<Item>();

			if (lightArea != null && !_lights.Contains(lightArea))
			{
				_lights.Add(lightArea);
			}

			if (item != null && !_items.Contains(item))
			{
				_items.Add(item);
			}
		}

		private void OnTriggerExit2D(Collider2D otherCollider)
		{
			LightArea lightArea = otherCollider.GetComponent<LightArea>();
			Item item = otherCollider.GetComponent<Item>();

			if (lightArea != null)
			{
				_lights.Remove(lightArea);
			}

			if (item != null)
			{
				_items.Remove(item);
			}
		}

		#endregion

		#region Quick Save Functions

		public void QuickSave()
		{
			_playerQuickSave.Position = transform.position;
			_playerQuickSave.Direction = transform.localScale.x;
			_playerQuickSave.Health = Health;
			_playerQuickSave.Mana = Spellcaster.CurrentMana;
			_playerQuickSave.Frozen = PlatformerCharacter.Frozen;
			_playerQuickSave.Spell = Spellcaster.CurrentSpell;
			_playerQuickSave.Inventory.Clear();
			_playerQuickSave.Inventory.AddRange(Inventory);

			if (_gadgetThrower != null)
			{
				_gadgetThrower.QuickSave();
			}
		}

		public void QuickLoad()
		{
			transform.position = _playerQuickSave.Position;
			if (transform.localScale != new Vector3(_playerQuickSave.Direction, transform.localScale.y, transform.localScale.z))
			{
				Flip();
			}
			Rigidbody.linearVelocity = Vector2.zero;
			Health = _playerQuickSave.Health;
			Dead = false;
			_falling = false;
			Animator.SetBool(DeadHash, false);
			_deathScreenLoaded = false;
			UpdateHealthBar();
			Spellcaster.CurrentMana = _playerQuickSave.Mana;
			Freeze(_playerQuickSave.Frozen);
			Spellcaster.CurrentSpell = _playerQuickSave.Spell;
			Inventory.Clear();
			Inventory.AddRange(_playerQuickSave.Inventory);

			if (_gadgetThrower != null)
			{
				_gadgetThrower.QuickLoad();
			}
		}

		#endregion
	}
}

using System;
using GameManager;
using Player;
using UnityEngine;

namespace Gadgets
{
	public enum GadgetType
	{
		Knife,
		SmokeBomb,
		Grenade
	}

	// The Player's belt of throwables. Each level hands out a limited number of each gadget.
	// Cycle Gadget picks one; tap Throw Gadget for a quick throw ahead, or hold it to aim (mouse or right stick) and release to throw.
	[RequireComponent(typeof(PlayerController))]
	public class GadgetThrower : MonoBehaviour
	{
		[Serializable]
		private struct GadgetQuickSave
		{
			public int Knives;
			public int SmokeBombs;
			public int Grenades;
			public GadgetType Selected;
		}

		[Header("Supplies for the level")]
		public int KnifeCount = 5;
		public int SmokeBombCount = 3;
		public int GrenadeCount = 3;

		[Header("Prefabs")]
		public ThrowingKnife KnifePrefab;
		public SmokeBomb SmokeBombPrefab;
		public Grenade GrenadePrefab;
		public Sprite TrajectoryDotSprite;

		[Header("Throwing")]
		// Where thrown gadgets start (falls back to the Player's position)
		public Transform ThrowPoint;
		public float KnifeSpeed = 24f;
		public float MinimumBombSpeed = 5f;
		public float MaximumBombSpeed = 13f;
		// How far the cursor has to be from the Player for a full-strength bomb throw
		public float FullPowerAimDistance = 9f;
		public float ThrowCooldown = 0.4f;
		// What the aiming arc stops at
		public LayerMask WhatBlocksThrows;

		public GadgetType CurrentGadget { get; private set; } = GadgetType.Knife;
		public bool IsAiming { get; private set; }

		// Raised whenever the selected gadget or any of the counts change
		public event Action OnGadgetsChanged;

		#region Constants

		private const int GadgetTypeCount = 3;

		// Holding Throw for less than this counts as a quick throw straight ahead
		private const float QuickThrowTime = 0.18f;
		// Quick-thrown bombs go up at this angle (degrees) at this fraction of full strength
		private const float QuickThrowAngle = 35f;
		private const float QuickThrowPower = 0.55f;

		// Right stick deadzone, and how far the Cycle Gadget axis must move to count as a press
		private const float StickDeadzone = 0.25f;
		private const float CyclePressedThreshold = 0.5f;
		private const float CycleReleasedThreshold = 0.2f;

		private const float CursorRaycastDistance = 100f;

		#endregion

		private PlayerController _playerController;
		private Camera _camera;
		private TrajectoryPreview _trajectoryPreview;

		private int _knives;
		private int _smokeBombs;
		private int _grenades;

		private float _aimStartTime;
		private float _nextThrowTime;
		private bool _cycleReleased = true;

		private GadgetQuickSave _quickSave;

		#region Start Functions

		private void Awake()
		{
			_knives = KnifeCount;
			_smokeBombs = SmokeBombCount;
			_grenades = GrenadeCount;
		}

		private void Start()
		{
			_playerController = GetComponent<PlayerController>();
			_camera = Camera.main;

			_trajectoryPreview = new GameObject("Throw Trajectory").AddComponent<TrajectoryPreview>();
			_trajectoryPreview.Init(TrajectoryDotSprite, WhatBlocksThrows);

			QuickSave();
			OnGadgetsChanged?.Invoke();
		}

		private void OnDestroy()
		{
			if (_trajectoryPreview != null)
			{
				Destroy(_trajectoryPreview.gameObject);
			}
		}

		#endregion

		#region Public Functions

		public int GetCount(GadgetType gadget)
		{
			return gadget switch
			{
				GadgetType.Knife => _knives,
				GadgetType.SmokeBomb => _smokeBombs,
				_ => _grenades
			};
		}

		public void SelectGadget(GadgetType gadget)
		{
			if (CurrentGadget == gadget)
			{
				return;
			}

			CancelAim();
			CurrentGadget = gadget;
			OnGadgetsChanged?.Invoke();
		}

		// Throw the current gadget with the given velocity (used by the input handling below, and by tests).
		// Returns the thrown gadget, or null if there are none of that kind left.
		public ThrownGadget ThrowCurrentGadget(Vector2 velocity)
		{
			if (GetCount(CurrentGadget) <= 0)
			{
				return null;
			}

			ThrownGadget prefab = GetPrefab(CurrentGadget);
			if (prefab == null)
			{
				return null;
			}

			// Turn to face the throw
			if (velocity.x != 0f && Mathf.Sign(velocity.x) != Mathf.Sign(transform.localScale.x))
			{
				_playerController.Flip();
			}

			ThrownGadget gadget = Instantiate(prefab, GetThrowOrigin(), Quaternion.identity);
			gadget.Throw(velocity, _playerController);

			SetCount(CurrentGadget, GetCount(CurrentGadget) - 1);
			_nextThrowTime = Time.time + ThrowCooldown;

			// Throwing breaks Shadow Sink and Mimic, just like attacking does
			_playerController.Spellcaster.EndSpell(_playerController.Spellcaster.CurrentSpell);
			_playerController.PlayThrowAnimation();
			AudioManager.Instance.PlaySound(SoundNames.GadgetThrow);

			OnGadgetsChanged?.Invoke();
			return gadget;
		}

		#endregion

		#region Update Functions

		private void Update()
		{
			if (!CanThrow())
			{
				CancelAim();
				return;
			}

			HandleCycleInput();
			HandleThrowInput();
		}

		// Gadgets follow the same rules as attacking: not while hiding, frozen, dead, or in a menu.
		private bool CanThrow()
		{
			if (!_playerController.CanAttack || !_playerController.GetStatus() || Time.timeScale <= 0f)
			{
				return false;
			}

			return MenuSwitcher.Instance == null || MenuSwitcher.Instance.SelectedMenu == MenuIndexes.InGameHud;
		}

		private void HandleCycleInput()
		{
			float cycleAxis = Input.GetAxisRaw(InputNames.CycleGadget);
			if (Mathf.Abs(cycleAxis) < CycleReleasedThreshold)
			{
				_cycleReleased = true;
				return;
			}

			if (!_cycleReleased || Mathf.Abs(cycleAxis) < CyclePressedThreshold)
			{
				return;
			}

			_cycleReleased = false;
			int step = cycleAxis > 0f ? 1 : -1;
			SelectGadget((GadgetType)(((int)CurrentGadget + step + GadgetTypeCount) % GadgetTypeCount));
			AudioManager.Instance.PlaySound(SoundNames.Swish);
		}

		private void HandleThrowInput()
		{
			if (Input.GetButtonDown(InputNames.ThrowGadget) && Time.time >= _nextThrowTime && GetCount(CurrentGadget) > 0)
			{
				StartAim();
			}

			if (!IsAiming)
			{
				return;
			}

			// The same abort input the aimed spells use
			if (Input.GetKeyDown(KeyCode.F) || Input.GetButtonDown(InputNames.Exit))
			{
				CancelAim();
				return;
			}

			bool quickThrow = Time.time - _aimStartTime < QuickThrowTime;
			Vector2 velocity = quickThrow ? GetQuickThrowVelocity() : GetAimedVelocity();

			if (Input.GetButtonUp(InputNames.ThrowGadget))
			{
				CancelAim();
				ThrowCurrentGadget(velocity);
				return;
			}

			if (!quickThrow)
			{
				_trajectoryPreview.Show(GetThrowOrigin(), velocity, GetPrefab(CurrentGadget).FlightGravityScale);
			}
		}

		#endregion

		#region Aiming Functions

		private void StartAim()
		{
			IsAiming = true;
			_aimStartTime = Time.time;

			// Unlock and show the cursor so the Player can aim with the mouse, like the aimed spells do
			if (!InputManager.UsingGamepad)
			{
				Cursor.lockState = CursorLockMode.None;
				Cursor.visible = true;
			}
		}

		private void CancelAim()
		{
			if (!IsAiming)
			{
				return;
			}

			IsAiming = false;
			_trajectoryPreview.Hide();

			// Lock and hide the cursor again unless a menu is showing it
			if (CanThrow())
			{
				Cursor.lockState = CursorLockMode.Locked;
				Cursor.visible = false;
			}
		}

		private Vector2 GetQuickThrowVelocity()
		{
			float facing = Mathf.Sign(transform.localScale.x);
			if (CurrentGadget == GadgetType.Knife)
			{
				return new Vector2(facing * KnifeSpeed, 0f);
			}

			float angle = QuickThrowAngle * Mathf.Deg2Rad;
			float speed = Mathf.Lerp(MinimumBombSpeed, MaximumBombSpeed, QuickThrowPower);
			return new Vector2(facing * Mathf.Cos(angle), Mathf.Sin(angle)) * speed;
		}

		// Aim at the cursor with the mouse, or along the right stick with a Gamepad.
		// Knives always fly at full speed; bombs are thrown harder the further away the aim is.
		private Vector2 GetAimedVelocity()
		{
			Vector2 direction;
			float power;

			if (InputManager.UsingGamepad)
			{
				Vector2 stick = new Vector2(Input.GetAxis(InputNames.MouseX), Input.GetAxis(InputNames.MouseY));
				if (stick.magnitude < StickDeadzone)
				{
					return GetQuickThrowVelocity();
				}

				direction = stick.normalized;
				power = Mathf.Clamp01(stick.magnitude);
			}
			else
			{
				Vector2 cursorPosition = _camera.ScreenToWorldPoint(Input.mousePosition);
				Vector2 toCursor = cursorPosition - GetThrowOrigin();
				if (toCursor.sqrMagnitude < 0.01f)
				{
					return GetQuickThrowVelocity();
				}

				direction = toCursor.normalized;
				power = Mathf.Clamp01(toCursor.magnitude / FullPowerAimDistance);
			}

			if (CurrentGadget == GadgetType.Knife)
			{
				return direction * KnifeSpeed;
			}

			return direction * Mathf.Lerp(MinimumBombSpeed, MaximumBombSpeed, power);
		}

		#endregion

		#region Helper Functions

		private Vector2 GetThrowOrigin()
		{
			return ThrowPoint != null ? ThrowPoint.position : transform.position;
		}

		private ThrownGadget GetPrefab(GadgetType gadget)
		{
			return gadget switch
			{
				GadgetType.Knife => KnifePrefab,
				GadgetType.SmokeBomb => SmokeBombPrefab,
				_ => GrenadePrefab
			};
		}

		private void SetCount(GadgetType gadget, int count)
		{
			count = Mathf.Max(count, 0);
			switch (gadget)
			{
				case GadgetType.Knife:
					_knives = count;
					break;
				case GadgetType.SmokeBomb:
					_smokeBombs = count;
					break;
				default:
					_grenades = count;
					break;
			}
		}

		#endregion

		#region Quick Save Functions

		public void QuickSave()
		{
			_quickSave.Knives = _knives;
			_quickSave.SmokeBombs = _smokeBombs;
			_quickSave.Grenades = _grenades;
			_quickSave.Selected = CurrentGadget;
		}

		public void QuickLoad()
		{
			CancelAim();

			_knives = _quickSave.Knives;
			_smokeBombs = _quickSave.SmokeBombs;
			_grenades = _quickSave.Grenades;
			CurrentGadget = _quickSave.Selected;

			OnGadgetsChanged?.Invoke();
		}

		#endregion
	}
}

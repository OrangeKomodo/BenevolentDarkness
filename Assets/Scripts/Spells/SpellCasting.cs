using Player;
using UI;
using UnityEngine;
using UnityEngine.UI;

namespace Spells
{
	public class SpellCasting : MonoBehaviour
	{
		public int SpellLevel = 1;

		public Translocation TranslocationPrefab;
		public ShadowSink ShadowSinkPrefab;
		public Mimic MimicPrefab;
		public Stasis StasisPrefab;
		public HellfireBlast HellfireBlastPrefab;
		public ExtremeForce ExtremeForcePrefab;
		public Traitor TraitorPrefab;
		public Transform FirePoint;
		public Transform InGameHUD;
		public Image ManaBar;

		public SpellNames CurrentSpell;
		public bool Hidden;

		public int ManaCap;
		public int CurrentMana;
		public float ManaRestoreTick;
		public int ManaRestoreAmount;
		public float ManaRestoreBegin;
		public Vector3 HellfireBlastOffset;

		public enum SpellNames
		{
			Translocation,
			ShadowSink,
			Mimic,
			Stasis,
			HellfireBlast,
			ExtremeForce,
			Traitor
		}

		#region Constants

		// The order spells appear in the HUD (and the number keys / ability wheel slots that select them)
		private static readonly SpellNames[] SpellSlots =
		{
			SpellNames.Translocation,
			SpellNames.ShadowSink,
			SpellNames.HellfireBlast,
			SpellNames.Mimic,
			SpellNames.ExtremeForce,
			SpellNames.Stasis,
			SpellNames.Traitor
		};

		// The Spell Level needed to use each slot above
		private static readonly int[] SpellSlotRequiredLevels = { 1, 1, 1, 2, 2, 3, 3 };

		// Keyboard shortcuts for each slot above
		private static readonly KeyCode[] SpellSlotKeys =
		{
			KeyCode.Alpha1, KeyCode.Alpha2, KeyCode.Alpha3, KeyCode.Alpha4, KeyCode.Alpha5, KeyCode.Alpha6, KeyCode.Alpha7
		};

		// How far in front of the Player the aimed spells start
		private const float SpellSpawnDistance = 5f;
		private const float StasisSpawnHeight = 2.5f;

		private const float HellfireBlastLifetime = 10f;
		private const float ExtremeForceLifetime = 3f;

		#endregion

		private float _nextManaRestoreTime;

		private PlayerController _playerController;
		private Rigidbody2D _rigidbody;

		private Translocation _currentTranslocationObject;
		private ShadowSink _currentShadowSinkObject;
		private Mimic _currentMimicObject;
		private Stasis _currentStasisObject;
		private Traitor _currentTraitorObject;

		private bool _canSpellCast = true;

		private bool _costingMana;
		private float _manaDeductTick;
		private int _manaTickCost;
		private float _nextManaDeductTime;

		private bool _triggerReleased = true;

		// +1 when the Player faces right, -1 when they face left
		private float Facing => Mathf.Sign(transform.localScale.x);

		private void Start()
		{
			_playerController = GetComponent<PlayerController>();
			_rigidbody = GetComponent<Rigidbody2D>();
		}

		private void Update()
		{
			if (_costingMana)
			{
				if (Time.time >= _nextManaDeductTime)
				{
					ManaDeductTick();
				}
			}
			else if (Time.time >= _nextManaRestoreTime)
			{
				ManaRestore();
			}

			HandleSpellKeys();
			CastSpell();

			ManaBar.fillAmount = (float)CurrentMana / ManaCap;
		}

		#region Mana Functions

		private void ManaDeductTick()
		{
			CurrentMana = Mathf.Max(CurrentMana - _manaTickCost, 0);

			if (CurrentMana == 0)
			{
				EndSpell(CurrentSpell);
			}

			_nextManaDeductTime = Time.time + _manaDeductTick;
		}

		private void ManaRestore()
		{
			if (CurrentMana < ManaCap)
			{
				CurrentMana = Mathf.Min(CurrentMana + ManaRestoreAmount, ManaCap);
			}

			_nextManaRestoreTime = Time.time + ManaRestoreTick;
		}

		private bool CheckMana(int manaCost)
		{
			return manaCost <= CurrentMana;
		}

		private void DeductMana(int manaCost)
		{
			CurrentMana -= manaCost;
			_nextManaRestoreTime = Time.time + ManaRestoreBegin;
		}

		// Start draining mana every tick while a spell is held (Shadow Sink and Mimic)
		private void StartManaDrain(int manaTickCost, float manaDeductTick)
		{
			_costingMana = true;
			_manaDeductTick = manaDeductTick;
			_manaTickCost = manaTickCost;
			_nextManaDeductTime = Time.time + _manaDeductTick;
		}

		private void StopManaDrain()
		{
			_costingMana = false;
			_manaDeductTick = 0f;
			_manaTickCost = 0;
		}

		#endregion

		#region Equip Functions

		// Equip spells with the number keys, as far as the current Spell Level allows
		private void HandleSpellKeys()
		{
			for (int slot = 0; slot < SpellSlots.Length; slot++)
			{
				if (SpellLevel >= SpellSlotRequiredLevels[slot] && Input.GetKeyDown(SpellSlotKeys[slot]))
				{
					EquipSpell(slot);
					InGameManagement.Instance.ChangeOutline(slot);
				}
			}
		}

		// Equip the spell in the given HUD slot (0-6)
		public void EquipSpell(int spellNumber)
		{
			if (spellNumber < 0 || spellNumber >= SpellSlots.Length)
			{
				return;
			}

			SpellNames newSpell = SpellSlots[spellNumber];
			if (CurrentSpell != newSpell)
			{
				EndSpell(CurrentSpell);
			}

			CurrentSpell = newSpell;
		}

		#endregion

		#region Cast Functions

		private void CastSpell()
		{
			if (!_canSpellCast)
			{
				return;
			}

			if (Input.GetAxis("Use Item") == 1f && _triggerReleased)
			{
				_triggerReleased = false;
				TryCastCurrentSpell();
			}

			if (Input.GetAxis("Use Item") == 0f)
			{
				_triggerReleased = true;
				HandleSpellInputReleased();
			}
		}

		private void TryCastCurrentSpell()
		{
			switch (CurrentSpell)
			{
				case SpellNames.Translocation when CheckMana(TranslocationPrefab.ManaCost):
				{
					_currentTranslocationObject = Instantiate(TranslocationPrefab, GetSpawnPosition(0f), transform.rotation, transform);
					_currentTranslocationObject.Init(_playerController, this);
					EndSpell(SpellNames.ShadowSink);
					EndSpell(SpellNames.Mimic);
					break;
				}
				case SpellNames.ShadowSink when CheckMana(ShadowSinkPrefab.ManaCost):
				{
					// The Player has to be standing still to sink into the shadows
					if (_currentShadowSinkObject == null && _rigidbody.linearVelocity.x == 0f)
					{
						_currentShadowSinkObject = Instantiate(ShadowSinkPrefab, transform.position, transform.rotation);
						_currentShadowSinkObject.Init(_playerController, this);
						DeductMana(_currentShadowSinkObject.ManaCost);
						Hidden = true;
						StartManaDrain(_currentShadowSinkObject.ManaTickCost, _currentShadowSinkObject.ManaDeductTick);
					}

					EndSpell(SpellNames.Mimic);
					break;
				}
				case SpellNames.Mimic when CheckMana(MimicPrefab.ManaCost) && !_playerController.IsSeen:
				{
					if (_currentMimicObject == null)
					{
						_currentMimicObject = Instantiate(MimicPrefab, GetSpawnPosition(0f), transform.rotation, transform);
						_currentMimicObject.Init(_playerController, this);
					}

					EndSpell(SpellNames.ShadowSink);
					break;
				}
				case SpellNames.HellfireBlast when CheckMana(HellfireBlastPrefab.ManaCost):
				{
					HellfireBlast hellfireBlastObject = Instantiate(HellfireBlastPrefab, FirePoint.position + HellfireBlastOffset, GetFacingRotation());
					hellfireBlastObject.Init(_playerController, this);
					Destroy(hellfireBlastObject.gameObject, HellfireBlastLifetime);
					DeductMana(HellfireBlastPrefab.ManaCost);
					EndSpell(SpellNames.ShadowSink);
					EndSpell(SpellNames.Mimic);
					break;
				}
				case SpellNames.ExtremeForce when CheckMana(ExtremeForcePrefab.ManaCost):
				{
					ExtremeForce extremeForceObject = Instantiate(ExtremeForcePrefab, FirePoint.position, GetFacingRotation());
					extremeForceObject.Init(_playerController, this);
					Destroy(extremeForceObject.gameObject, ExtremeForceLifetime);
					DeductMana(ExtremeForcePrefab.ManaCost);
					EndSpell(SpellNames.ShadowSink);
					EndSpell(SpellNames.Mimic);
					break;
				}
				case SpellNames.Stasis when CheckMana(StasisPrefab.ManaCost):
				{
					_currentStasisObject = Instantiate(StasisPrefab, GetSpawnPosition(StasisSpawnHeight), transform.rotation);
					_currentStasisObject.Init(_playerController, this);
					EndSpell(SpellNames.ShadowSink);
					EndSpell(SpellNames.Mimic);
					break;
				}
				case SpellNames.Traitor when CheckMana(TraitorPrefab.ManaCost):
				{
					if (_currentTraitorObject == null)
					{
						_currentTraitorObject = Instantiate(TraitorPrefab, GetSpawnPosition(0f), transform.rotation, transform);
						_currentTraitorObject.Init(_playerController, this);
					}

					EndSpell(SpellNames.ShadowSink);
					EndSpell(SpellNames.Mimic);
					break;
				}
			}
		}

		// Letting go of the spell input cancels a Mimic that hasn't disguised the Player yet, and any Traitor
		private void HandleSpellInputReleased()
		{
			if (CurrentSpell == SpellNames.Mimic && _currentMimicObject != null && !_currentMimicObject.Disguised)
			{
				EndSpell(SpellNames.Mimic);
				Destroy(_currentMimicObject.gameObject);
			}
			else if (CurrentSpell == SpellNames.Traitor && _currentTraitorObject != null)
			{
				EndSpell(SpellNames.Traitor);
				Destroy(_currentTraitorObject.gameObject);
			}
		}

		// The spot in front of the Player (scaled by their facing) where aimed spells start
		private Vector3 GetSpawnPosition(float height)
		{
			return transform.position + new Vector3(SpellSpawnDistance * transform.localScale.x, height, 0f);
		}

		// Rotation that makes a projectile's transform.right point the way the Player faces
		private Quaternion GetFacingRotation()
		{
			return Quaternion.LookRotation(Vector3.forward * Facing);
		}

		#endregion

		#region Spell Callbacks

		public void EndSpell(SpellNames spell)
		{
			switch (spell)
			{
				case SpellNames.Translocation when _currentTranslocationObject != null:
					Destroy(_currentTranslocationObject.gameObject);
					break;
				case SpellNames.ShadowSink when _currentShadowSinkObject != null:
					_currentShadowSinkObject.EndShadowSink();
					Hidden = false;
					StopManaDrain();
					break;
				case SpellNames.Mimic when _currentMimicObject != null:
					_currentMimicObject.EndMimic();
					StopManaDrain();
					break;
				case SpellNames.Traitor when _currentTraitorObject != null:
					_currentTraitorObject.EndTraitor();
					break;
			}
		}

		public void SetCanSpellcast(bool canSpellcast)
		{
			if (!canSpellcast)
			{
				EndSpell(CurrentSpell);
			}

			_canSpellCast = canSpellcast;
		}

		public void TranslocationOccured()
		{
			DeductMana(_currentTranslocationObject.ManaCost);
		}

		public void Disguised()
		{
			DeductMana(_currentMimicObject.ManaCost);
			StartManaDrain(_currentMimicObject.ManaTickCost, _currentMimicObject.ManaDeductTick);
		}

		public void StasisOccured()
		{
			DeductMana(_currentStasisObject.ManaCost);
		}

		public void Corrupted()
		{
			DeductMana(_currentTraitorObject.ManaCost);
		}

		#endregion
	}
}

using System;
using System.Collections;
using GameManager;
using Spells;
using UnityEngine;
using UnityEngine.UI;

namespace UI
{
	public class InGameManagement : Singleton<InGameManagement>
	{
		[Serializable]
		private struct AbilitiesAssetSet
		{
			public Image Image;
			public Image BackgroundImage;
			public Outline Outline;
		}

		[Serializable]
		private struct ActionsAssetSet
		{
			public Image Image;
			public Text Text;
		}

		// The groups of HUD icons that fade in and out together
		private enum IconGroup
		{
			Use,
			Attack,
			Abilities
		}

		// The HUD elements that pop up for a while and then fade away again
		private enum PopUp
		{
			Abilities,
			MissionText
		}

		[SerializeField] private string StartingMissionText;
		[SerializeField] private AbilitiesAssetSet[] AbilitiesAssets;
		[SerializeField] private ActionsAssetSet UseAssets;
		[SerializeField] private ActionsAssetSet SubdueAssets;
		[SerializeField] private ActionsAssetSet KillAssets;
		[SerializeField] private Text MissionText;

		private const float FadeTime = 0.1f;
		private const float AbilitiesPopUpTime = 1f;
		private const float MissionTextPopUpTime = 3f;
		private const float AbilityWheelThreshold = 0.19f;
		private const float AbilityWheelDelay = 0.15f;

		private SpellCasting _spellCaster;

		private int _currentSpellNumber = 0;
		private int _spellCount;

		private bool _abilitiesPoppedUp = false;

		private float _nextChangeTime;

		private void Start()
		{
			_spellCaster = GameObject.FindGameObjectWithTag(Tags.Player).GetComponent<SpellCasting>();

			// Spell Levels 1, 2 and 3 unlock 3, 5 and 7 spells
			_spellCount = Mathf.Min(_spellCaster.SpellLevel * 2 + 1, AbilitiesAssets.Length);

			ApplyAbilitiesColor(Color.clear);
			ApplyActionsColor(UseAssets, Color.clear);
			ApplyActionsColor(SubdueAssets, Color.clear);
			ApplyActionsColor(KillAssets, Color.clear);

			LoadMissionText(StartingMissionText);
		}

		// The HUD is disabled while paused, which kills any running fades - don't leave anything stuck half way
		private void OnEnable()
		{
			_abilitiesPoppedUp = false;

			// Only once Start has run
			if (_spellCaster != null)
			{
				ApplyAbilitiesColor(Color.clear);
			}
		}

		private void Update()
		{
			HandleAbilityWheel();

			if (Input.GetButtonDown("Cancel"))
			{
				PauseGame();
			}
		}

		// Holding Change Item shows the abilities, and moving left / right picks one to equip when it's released
		private void HandleAbilityWheel()
		{
			if (Input.GetButtonDown("Change Item"))
			{
				StartCoroutine(Transition(IconGroup.Abilities, Color.clear, Color.white));
			}
			else if (Input.GetButton("Change Item"))
			{
				float controllerX = Input.GetAxis("Mouse X");
				if (_nextChangeTime <= Time.time && Mathf.Abs(controllerX) > AbilityWheelThreshold)
				{
					AudioManager.Instance.PlaySound(SoundNames.Swish);
					int step = controllerX > 0f ? 1 : -1;
					_currentSpellNumber = (_spellCount + _currentSpellNumber + step) % _spellCount;
					ChangeOutline(_currentSpellNumber);
					_nextChangeTime = Time.time + AbilityWheelDelay;
				}
			}
			else if (Input.GetButtonUp("Change Item"))
			{
				StartCoroutine(Transition(IconGroup.Abilities, Color.white, Color.clear));
				_spellCaster.EquipSpell(_currentSpellNumber);
			}
		}

		private void PauseGame()
		{
			AudioManager.Instance.PlaySound(SoundNames.Select);
			AudioManager.Instance.PauseSound(SoundNames.Alarm, true);
			if (!InputManager.UsingGamepad)
			{
				Cursor.lockState = CursorLockMode.None;
				Cursor.visible = true;
			}

			MissionText.color = Color.clear;
			Time.timeScale = 0;
			MenuSwitcher.Instance.LoadMenu(MenuIndexes.Pause);
		}

		public void ChangeOutline(int newSpell)
		{
			for (int i = 0; i < AbilitiesAssets.Length; i++)
			{
				AbilitiesAssets[i].Outline.enabled = newSpell == i;
			}

			// With the keyboard, briefly show the abilities so the Player can see what they picked
			if (!_abilitiesPoppedUp && !InputManager.UsingGamepad)
			{
				StartCoroutine(PopUpAnimation(PopUp.Abilities, AbilitiesPopUpTime));
			}
		}

		public void LoadUseIcon(bool load)
		{
			FadeIcons(IconGroup.Use, load);
		}

		public void LoadAttackIcons(bool load)
		{
			FadeIcons(IconGroup.Attack, load);
		}

		public void LoadMissionText(string newMissionText)
		{
			if (string.IsNullOrWhiteSpace(newMissionText))
			{
				return;
			}

			MissionText.text = newMissionText;
			StartCoroutine(PopUpAnimation(PopUp.MissionText, MissionTextPopUpTime));
		}

		private void FadeIcons(IconGroup group, bool fadeIn)
		{
			// Coroutines can't run on a disabled HUD
			if (!isActiveAndEnabled)
			{
				return;
			}

			StartCoroutine(fadeIn
				? Transition(group, Color.clear, Color.white)
				: Transition(group, Color.white, Color.clear));
		}

		private void ApplyAbilitiesColor(Color color)
		{
			for (int i = 0; i < _spellCount; i++)
			{
				AbilitiesAssets[i].Image.color = color;
				AbilitiesAssets[i].BackgroundImage.color = color;
			}
		}

		private void ApplyActionsColor(ActionsAssetSet actionAssetSet, Color color)
		{
			actionAssetSet.Image.color = color;
			actionAssetSet.Text.color = color;
		}

		private void ApplyIconGroupColor(IconGroup group, Color color)
		{
			switch (group)
			{
				case IconGroup.Use:
					ApplyActionsColor(UseAssets, color);
					break;
				case IconGroup.Attack:
					ApplyActionsColor(SubdueAssets, color);
					ApplyActionsColor(KillAssets, color);
					break;
				case IconGroup.Abilities:
					ApplyAbilitiesColor(color);
					break;
			}
		}

		private void ApplyPopUpAlpha(PopUp popUp, float alpha)
		{
			Color color = Color.Lerp(Color.clear, Color.white, alpha);
			if (popUp == PopUp.Abilities)
			{
				ApplyAbilitiesColor(color);
			}
			else
			{
				MissionText.color = color;
			}
		}

		private IEnumerator Transition(IconGroup group, Color start, Color end)
		{
			float startTime = Time.time;
			float percent = 0;
			while (percent < 1)
			{
				percent = (Time.time - startTime) / FadeTime;
				ApplyIconGroupColor(group, Color.Lerp(start, end, percent));

				yield return null;
			}
		}

		// Fade in, wait, then fade back out
		private IEnumerator PopUpAnimation(PopUp popUp, float waitTime)
		{
			if (popUp == PopUp.Abilities)
			{
				_abilitiesPoppedUp = true;
			}

			float percent = 0f;
			float startTime = Time.time;
			while (percent < 1)
			{
				percent = (Time.time - startTime) / FadeTime;
				ApplyPopUpAlpha(popUp, percent);

				yield return null;
			}

			yield return new WaitForSeconds(waitTime);

			startTime = Time.time;
			while (percent > 0)
			{
				percent = 1 - (Time.time - startTime) / FadeTime;
				ApplyPopUpAlpha(popUp, percent);

				yield return null;
			}

			if (popUp == PopUp.Abilities)
			{
				_abilitiesPoppedUp = false;
			}
		}
	}
}

using System.Collections;
using GameManager;
using UnityEngine;

namespace Spells
{
	public class ShadowSink : Spell
	{
		public int ManaTickCost;

		public float TransitionTime = 0.5f;
		public Color VisibleColor;
		public Color HiddenColor;

		private const float ManaDeductTickPerSpellLevel = 0.5f;

		private float _manaDeductTick;
		public float ManaDeductTick => _manaDeductTick;

		private SpriteRenderer _playerSpriteRenderer;

		private Vector3 _playerHidePosition;
		private bool _hidden = false;
		private bool _ending = false;

		private void Start()
		{
			_manaDeductTick = SpellCaster.SpellLevel * ManaDeductTickPerSpellLevel;

			_playerSpriteRenderer = PlayerController.PlayerSprite;
			_playerHidePosition = PlayerController.transform.position;

			PlayerController.ShadowSink(true);
			StartCoroutine(Transition(VisibleColor, HiddenColor, true));
		}

		private void Update()
		{
			// If we're not hidden (or already coming out), we don't care
			if (!_hidden || _ending)
			{
				return;
			}

			if (Input.GetAxis("Use Item") == 1f
				|| Input.GetButtonDown("Exit")
				|| _playerHidePosition != PlayerController.transform.position)
			{
				SpellCaster.EndSpell(SpellCasting.SpellNames.ShadowSink);
			}
		}

		public void EndShadowSink()
		{
			// The spell can be ended from several places while it fades out - only start the fade once
			if (_ending)
			{
				return;
			}

			_ending = true;
			StopAllCoroutines();

			PlayerController.ShadowSink(false);
			StartCoroutine(Transition(HiddenColor, VisibleColor, false));
		}

		private IEnumerator Transition(Color start, Color end, bool hiding)
		{
			PlayerController.PlaySound(SoundNames.ShadowSink);
			float rawVisibility = PlayerController.RawVisibilityFactor;

			float startTime = Time.time;
			float percent = 0f;
			while (percent < 1f)
			{
				percent = Mathf.Clamp01((Time.time - startTime) / TransitionTime);

				_playerSpriteRenderer.color = Color.Lerp(start, end, percent);

				PlayerController.VisibilityFactor = rawVisibility * (hiding ? 1f - percent : percent);

				yield return null;
			}

			_hidden = hiding;

			// Once fully visible again, the spell is done
			if (!hiding)
			{
				Destroy(gameObject);
			}
		}
	}
}

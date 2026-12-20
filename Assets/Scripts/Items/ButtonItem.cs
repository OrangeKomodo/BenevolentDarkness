using AI.Sentry;
using GameManager;
using Player;
using UnityEngine;

namespace Items
{
	public class ButtonItem : Item
	{
		public Sprite ButtonPressed;
		public string AudioCueName = "Use Button";

		public Sentry[] SentriesToDisable;
		public Transform Trapdoor;
		public bool SingleUse = false;
		public bool Used = false;

		// Enough damage to disable any Sentry hooked up to the button
		private const float SentryDisableDamage = 100f;

		private PlayerController _playerController;

		private SpriteRenderer _spriteRenderer;
		private BoxCollider2D _boxCollider2D;

		private Sprite _unpressedSprite;
		private bool _trapdoorStartedActive;

		private void Start()
		{
			_playerController = GameObject.FindGameObjectWithTag(Tags.Player).GetComponent<PlayerController>();

			_spriteRenderer = GetComponent<SpriteRenderer>();
			_boxCollider2D = GetComponent<BoxCollider2D>();

			_unpressedSprite = _spriteRenderer.sprite;
			_trapdoorStartedActive = Trapdoor != null && Trapdoor.gameObject.activeSelf;
		}

		public override void Interact()
		{
			if (SingleUse && Used)
			{
				return;
			}

			_playerController.PlaySound(AudioCueName);

			SetPressedVisuals(true);

			for (int sentryIndex = 0; sentryIndex < SentriesToDisable.Length; ++sentryIndex)
			{
				SentriesToDisable[sentryIndex].TakeHit(SentryDisableDamage);
			}

			Used = true;
		}

		// Restore the button (and its trapdoor) when Quick Loading. The Sentries restore themselves.
		public void SetUsed(bool used)
		{
			Used = used;

			// Nothing to restore if the button hasn't started yet
			if (_spriteRenderer == null)
			{
				return;
			}

			SetPressedVisuals(used);
		}

		private void SetPressedVisuals(bool pressed)
		{
			_spriteRenderer.sprite = pressed ? ButtonPressed : _unpressedSprite;
			_boxCollider2D.enabled = !pressed;

			if (Trapdoor != null)
			{
				Trapdoor.gameObject.SetActive(!pressed && _trapdoorStartedActive);
			}
		}
	}
}

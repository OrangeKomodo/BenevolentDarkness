using AI.Guard;
using GameManager;
using Player;
using UnityEngine;

namespace Spells
{
	public class HellfireBlast : Spell
	{
		public float DamageDone;
		public float Speed;

		private Rigidbody2D _rigidbody;

		public override void Init(PlayerController playerController, SpellCasting spellCaster)
		{
			base.Init(playerController, spellCaster);
			DamageDone *= spellCaster.SpellLevel;
		}

		private void Start()
		{
			AudioManager.Instance.PlaySound(SoundNames.HellfireBlast);
			_rigidbody = GetComponent<Rigidbody2D>();

			_rigidbody.linearVelocity = transform.right * Speed;
		}

		private void OnTriggerEnter2D(Collider2D otherCollider)
		{
			// Burn the first living Guard hit
			if (otherCollider.CompareTag(Tags.Enemy))
			{
				Guard guard = otherCollider.GetComponent<Guard>();

				if (guard == null || guard.State == Guard.GuardState.Dead)
				{
					return;
				}

				guard.TakeHit(DamageDone);
				Destroy(gameObject);

				return;
			}

			// Fizzle out on walls and platforms
			if (otherCollider.CompareTag(Tags.Wall) || otherCollider.CompareTag(Tags.Platform))
			{
				Destroy(gameObject);
			}
		}
	}
}

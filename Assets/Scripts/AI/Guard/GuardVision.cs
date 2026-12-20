using System.Collections.Generic;
using GameManager;
using UnityEngine;

namespace AI.Guard
{
	public class GuardVision : EnemyVision
	{
		private bool _inRange = false;
		private bool _wasInRange = false;

		private Guard _guard;
		private CircleCollider2D _attackCollider;

		private readonly List<Guard> _visibleGuards = new List<Guard>();
		private readonly List<Guard> _incapacitatedGuards = new List<Guard>();

		protected override void Start()
		{
			base.Start();

			_guard = GetComponentInParent<Guard>();
			_attackCollider = GetComponent<CircleCollider2D>();
		}

		protected override void Update()
		{
			base.Update();

			SearchForOtherGuards();
		}

		// Guards can't see the Player while they're disguised or sunk into the shadows.
		protected override bool PlayerIsUndetectable => PlayerController.DisguisedAsGuard || PlayerController.InShadowSink;

		// Let the Guard know when the Player steps in and out of melee range.
		protected override void OnPlayerInVisionCone()
		{
			if (_inRange && !_wasInRange)
			{
				_guard.SetPlayerInMeleeRange();
				_wasInRange = true;
			}

			if (!_inRange && _wasInRange)
			{
				_guard.SetPlayerOutOfMeleeRange();
				_wasInRange = false;
			}
		}

		// Look for incapacitated Guards on the same floor.
		private void SearchForOtherGuards()
		{
			Transform floor = transform.parent.parent.parent;

			for (int fellowGuardIndex = 0; fellowGuardIndex < _visibleGuards.Count; fellowGuardIndex++)
			{
				Guard fellowGuard = _visibleGuards[fellowGuardIndex];

				if (!fellowGuard.IsIncapacitated)
				{
					continue;
				}

				if (fellowGuard.transform.parent.parent != floor)
				{
					continue;
				}

				if (_incapacitatedGuards.Contains(fellowGuard))
				{
					continue;
				}

				_incapacitatedGuards.Add(fellowGuard);
				_guard.FoundGuard(fellowGuard);
			}
		}

		private void UpdateMeleeRange()
		{
			_inRange = _attackCollider.IsTouching(PlayerBodyCollider) || _attackCollider.IsTouching(PlayerFeetCollider);
		}

		protected override void OnTriggerEnter2D(Collider2D otherCollider)
		{
			base.OnTriggerEnter2D(otherCollider);

			if (otherCollider.CompareTag(Tags.Player))
			{
				UpdateMeleeRange();
			}

			if (otherCollider.name.Equals(ObjectNames.GuardActual))
			{
				Guard fellowGuard = otherCollider.GetComponent<Guard>();
				if (fellowGuard != null && !_visibleGuards.Contains(fellowGuard))
				{
					_visibleGuards.Add(fellowGuard);
				}
			}
		}

		protected override void OnTriggerExit2D(Collider2D otherCollider)
		{
			base.OnTriggerExit2D(otherCollider);

			if (otherCollider.CompareTag(Tags.Player))
			{
				UpdateMeleeRange();
			}

			if (otherCollider.name.Equals(ObjectNames.GuardActual))
			{
				_visibleGuards.Remove(otherCollider.GetComponent<Guard>());
			}
		}
	}
}

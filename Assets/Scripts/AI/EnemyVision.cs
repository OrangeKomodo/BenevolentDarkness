using GameManager;
using Gadgets;
using Player;
using UnityEngine;

namespace AI
{
	// Tracks whether the Player is inside an Enemy's vision cone and has line of sight to them,
	// and reports it to the Enemy this vision belongs to.
	public abstract class EnemyVision : MonoBehaviour
	{
		// The furthest the line of sight raycast will reach
		private const float MaxSightDistance = 15f;

		protected PlayerController PlayerController;
		protected BoxCollider2D PlayerBodyCollider;
		protected CircleCollider2D PlayerFeetCollider;

		private Enemy _enemy;
		private PolygonCollider2D _visionCollider;
		private int _lineOfSightMask;

		private bool _boxVisible = false;
		private bool _circleVisible = false;

		protected virtual void Start()
		{
			_enemy = GetComponentInParent<Enemy>();
			_visionCollider = GetComponentInParent<PolygonCollider2D>();

			PlayerController = GameObject.FindGameObjectWithTag(Tags.Player).GetComponent<PlayerController>();
			PlayerBodyCollider = PlayerController.GetComponent<BoxCollider2D>();
			PlayerFeetCollider = PlayerController.GetComponent<CircleCollider2D>();

			_lineOfSightMask = Layers.EnemyLineOfSightMask;
		}

		protected virtual void Update()
		{
			SearchForPlayer();
		}

		// Whether the Player currently can't be seen by this Enemy at all (e.g. disguised).
		protected virtual bool PlayerIsUndetectable => PlayerController.DisguisedAsGuard;

		// Called every frame the Player is inside the vision cone, before line of sight is checked.
		protected virtual void OnPlayerInVisionCone() { }

		private void SearchForPlayer()
		{
			// A dazed Enemy sees nothing, and nobody can see the Player while they're inside a smoke cloud
			if (PlayerIsUndetectable || _enemy.IsDazed || PlayerController.InSmoke || (!_boxVisible && !_circleVisible))
			{
				_enemy.LostPlayer();
				return;
			}

			OnPlayerInVisionCone();

			// Make sure there's nothing between the Enemy and the Player
			Vector2 visionPosition = transform.position;
			Vector2 playerDirection = PlayerController.transform.position - transform.position;
			float clampedDistance = Mathf.Min(playerDirection.magnitude, MaxSightDistance);

			Debug.DrawRay(visionPosition, playerDirection.normalized * clampedDistance, Color.yellow);
			RaycastHit2D playerRayHit = Physics2D.Raycast(visionPosition, playerDirection, clampedDistance, _lineOfSightMask);

			// Smoke between the Enemy and the Player blocks the view just like a wall
			bool blockedBySmoke = SmokeCloud.BlocksLineOfSight(visionPosition, playerRayHit.point);
			if (playerRayHit.collider != null && playerRayHit.collider.CompareTag(Tags.Player) && !blockedBySmoke)
			{
				_enemy.CheckSeesPlayer(PlayerController.VisibilityFactor);
				return;
			}

			_enemy.LostPlayer();
		}

		protected virtual void OnTriggerEnter2D(Collider2D otherCollider)
		{
			if (!otherCollider.CompareTag(Tags.Player))
			{
				return;
			}

			if (otherCollider == PlayerBodyCollider)
			{
				_boxVisible = true;
			}
			else if (otherCollider == PlayerFeetCollider)
			{
				_circleVisible = true;
			}
		}

		protected virtual void OnTriggerExit2D(Collider2D otherCollider)
		{
			if (!otherCollider.CompareTag(Tags.Player))
			{
				return;
			}

			if (otherCollider == PlayerBodyCollider)
			{
				// Other colliders on this object can raise exits too, so make sure the vision cone itself lost the Player
				if (_visionCollider == null || !_visionCollider.IsTouching(PlayerBodyCollider))
				{
					_boxVisible = false;
				}
			}
			else if (otherCollider == PlayerFeetCollider)
			{
				_circleVisible = false;
			}
		}
	}
}

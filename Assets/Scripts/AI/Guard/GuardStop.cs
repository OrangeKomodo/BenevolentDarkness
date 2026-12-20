using UnityEngine;

namespace AI.Guard
{
	public class GuardStop : MonoBehaviour
	{
		public Guard Guard;
		public bool Stationary;
		public float IdleTime = 0f;
		public Vector2 IdleDirection;
		public Transform NextStop;

		private void OnTriggerEnter2D(Collider2D otherCollider)
		{
			if (otherCollider.gameObject == Guard.gameObject && Guard.NextStop == transform)
			{
				ForceUpdate();
			}
		}

		public void ForceUpdate()
		{
			// Stationary Guards stay at this stop forever
			if (Stationary)
			{
				Guard.StopReached(Mathf.Infinity, IdleDirection, transform);
				return;
			}

			Guard.StopReached(IdleTime, IdleDirection, NextStop);
		}
	}
}

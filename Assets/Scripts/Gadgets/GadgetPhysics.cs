using UnityEngine;

namespace Gadgets
{
	// Raycasting helpers shared by the knife flight and the aiming arc.
	public static class GadgetPhysics
	{
		// One-way platforms only stop things coming down onto them from above.
		public static bool PassesThrough(RaycastHit2D hit, Vector2 velocity)
		{
			if (!hit.collider.usedByEffector)
			{
				return false;
			}

			PlatformEffector2D effector = hit.collider.GetComponent<PlatformEffector2D>();
			return effector != null && effector.useOneWay && (velocity.y > 0f || hit.normal.y <= 0f);
		}

		// The first hit along a ray that isn't a one-way platform being passed through from below (or -1 if there's none).
		public static int FirstBlockingHit(RaycastHit2D[] hits, int hitCount, Vector2 velocity)
		{
			for (int hitIndex = 0; hitIndex < hitCount; hitIndex++)
			{
				if (!PassesThrough(hits[hitIndex], velocity))
				{
					return hitIndex;
				}
			}

			return -1;
		}
	}
}

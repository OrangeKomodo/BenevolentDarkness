using UnityEngine;

namespace Gadgets
{
	// A dotted arc showing where a gadget will fly while the Player aims a throw. It stops at the first wall or floor in the way.
	public class TrajectoryPreview : MonoBehaviour
	{
		#region Constants

		private const int DotCount = 18;
		private const int StepsPerDot = 2;
		private const float SimulationStep = 0.025f;
		private const int SortingOrder = 20;
		private const float FirstDotAlpha = 0.95f;
		private const float LastDotAlpha = 0.25f;

		#endregion

		private SpriteRenderer[] _dots;
		private ContactFilter2D _blockingFilter;
		private readonly RaycastHit2D[] _hits = new RaycastHit2D[4];

		public void Init(Sprite dotSprite, LayerMask whatBlocksThrows)
		{
			_blockingFilter = new ContactFilter2D { useTriggers = false };
			_blockingFilter.SetLayerMask(whatBlocksThrows);

			_dots = new SpriteRenderer[DotCount];
			for (int dotIndex = 0; dotIndex < DotCount; dotIndex++)
			{
				GameObject dot = new GameObject("Dot " + dotIndex);
				dot.transform.SetParent(transform, false);

				SpriteRenderer dotRenderer = dot.AddComponent<SpriteRenderer>();
				dotRenderer.sprite = dotSprite;
				dotRenderer.sortingOrder = SortingOrder;
				dotRenderer.color = new Color(1f, 1f, 1f, Mathf.Lerp(FirstDotAlpha, LastDotAlpha, dotIndex / (float)(DotCount - 1)));
				_dots[dotIndex] = dotRenderer;
			}

			Hide();
		}

		// Simulate the throw and lay the dots along the path.
		public void Show(Vector2 start, Vector2 velocity, float gravityScale)
		{
			gameObject.SetActive(true);

			Vector2 gravity = Physics2D.gravity * gravityScale;
			Vector2 position = start;
			int placedDots = 0;
			bool blocked = false;

			for (int step = 1; placedDots < DotCount && !blocked; step++)
			{
				Vector2 nextPosition = position + velocity * SimulationStep + 0.5f * SimulationStep * SimulationStep * gravity;

				Vector2 travel = nextPosition - position;
				int hitCount = Physics2D.Raycast(position, travel.normalized, _blockingFilter, _hits, travel.magnitude);
				int blockingHit = GadgetPhysics.FirstBlockingHit(_hits, hitCount, velocity);
				if (blockingHit >= 0)
				{
					nextPosition = _hits[blockingHit].point;
					blocked = true;
				}

				velocity += gravity * SimulationStep;

				position = nextPosition;

				if (blocked || step % StepsPerDot == 0)
				{
					_dots[placedDots].transform.position = position;
					_dots[placedDots].enabled = true;
					placedDots++;
				}
			}

			for (int dotIndex = placedDots; dotIndex < DotCount; dotIndex++)
			{
				_dots[dotIndex].enabled = false;
			}
		}

		public void Hide()
		{
			gameObject.SetActive(false);
		}
	}
}

using UnityEngine;

namespace Gadgets
{
	// Plays a short run of sprite frames once (e.g. the grenade's burst), then removes the object.
	[RequireComponent(typeof(SpriteRenderer))]
	public class FrameAnimation : MonoBehaviour
	{
		public Sprite[] Frames;
		public float FramesPerSecond = 16f;
		public bool DestroyWhenFinished = true;

		private SpriteRenderer _spriteRenderer;
		private float _startTime;

		private void Awake()
		{
			_spriteRenderer = GetComponent<SpriteRenderer>();
			_startTime = Time.time;
			ShowFrame(0);
		}

		private void Update()
		{
			if (Frames == null || Frames.Length == 0)
			{
				return;
			}

			int frame = Mathf.FloorToInt((Time.time - _startTime) * FramesPerSecond);
			if (frame >= Frames.Length)
			{
				if (DestroyWhenFinished)
				{
					Destroy(gameObject);
					return;
				}

				frame = Frames.Length - 1;
			}

			ShowFrame(frame);
		}

		private void ShowFrame(int frame)
		{
			if (Frames != null && frame < Frames.Length)
			{
				_spriteRenderer.sprite = Frames[frame];
			}
		}
	}
}

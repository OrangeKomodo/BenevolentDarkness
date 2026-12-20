using UnityEngine;

namespace AI
{
	// The eye over an Enemy's head. It fills from the bottom as Suspicion rises, shifting from amber to red,
	// shows a "?" while the Enemy is suspicious, and a pulsing "!" while it's chasing or searching for the Player.
	public class SuspicionMeter : MonoBehaviour
	{
		public enum Alert
		{
			Calm,
			Suspicious,
			Alarmed,
			Hidden
		}

		[Header("Renderers")]
		public SpriteRenderer Frame;
		public SpriteRenderer Fill;
		public SpriteRenderer Pupil;
		public SpriteRenderer Halo;
		public SpriteRenderer Glyph;

		[Header("Sprites")]
		// Fill sprites from empty (index 0) to full, one per row of the eye
		public Sprite[] FillLevels;
		public Sprite QuestionMark;
		public Sprite ExclamationMark;

		[Header("Colors")]
		public Color LowSuspicionColor = new Color(1f, 0.71f, 0.18f);
		public Color HighSuspicionColor = new Color(0.88f, 0.12f, 0.12f);
		public Color HaloColor = new Color(1f, 0.15f, 0.1f, 0.55f);

		#region Constants

		// Below this the meter fades away completely (if the Enemy is calm)
		private const float VisibleThreshold = 0.01f;
		private const float FadeSpeed = 6f;

		// The "!" pulses while the Enemy is alarmed
		private const float PulseFrequency = 2.5f;
		private const float PulseScale = 0.12f;
		private const float GlyphBobHeight = 0.04f;

		#endregion

		private float _alpha;
		private Vector3 _baseScale;
		private Vector3 _glyphBasePosition;

		private void Awake()
		{
			_baseScale = transform.localScale;
			if (Glyph != null)
			{
				_glyphBasePosition = Glyph.transform.localPosition;
			}

			Show(0f, Alert.Calm);
			_alpha = 0f;
			ApplyAlpha();
		}

		// Called by the Enemy every frame with its current Suspicion and state.
		public void Show(float suspicion, Alert alert)
		{
			suspicion = Mathf.Clamp01(suspicion);

			// Fade in when there's anything to show, and out again when the Enemy has calmed down
			bool visible = alert != Alert.Hidden && (suspicion > VisibleThreshold || alert != Alert.Calm);
			_alpha = Mathf.MoveTowards(_alpha, visible ? 1f : 0f, FadeSpeed * Time.deltaTime);

			if (FillLevels != null && FillLevels.Length > 0)
			{
				int level = Mathf.CeilToInt(suspicion * (FillLevels.Length - 1));
				Fill.sprite = FillLevels[Mathf.Clamp(level, 0, FillLevels.Length - 1)];
			}

			Fill.color = Color.Lerp(LowSuspicionColor, HighSuspicionColor, alert == Alert.Alarmed ? 1f : suspicion);

			UpdateGlyph(alert);
			UpdatePulse(alert);
			ApplyAlpha();
		}

		private void UpdateGlyph(Alert alert)
		{
			if (Glyph == null)
			{
				return;
			}

			Glyph.sprite = alert switch
			{
				Alert.Suspicious => QuestionMark,
				Alert.Alarmed => ExclamationMark,
				_ => null
			};
		}

		private void UpdatePulse(Alert alert)
		{
			bool alarmed = alert == Alert.Alarmed;
			float wave = alarmed ? (Mathf.Sin(Time.time * PulseFrequency * 2f * Mathf.PI) + 1f) * 0.5f : 0f;

			// Keep the eye (and the glyph) the right way round when the Enemy turns, since it's a child of their flipped transform
			float parentFacing = transform.parent != null && transform.parent.lossyScale.x < 0f ? -1f : 1f;
			float scale = 1f + wave * PulseScale;
			transform.localScale = new Vector3(Mathf.Abs(_baseScale.x) * parentFacing * scale, _baseScale.y * scale, _baseScale.z);

			if (Halo != null)
			{
				Halo.enabled = alarmed;
				Halo.color = new Color(HaloColor.r, HaloColor.g, HaloColor.b, HaloColor.a * (0.5f + 0.5f * wave));
			}

			if (Glyph != null)
			{
				Glyph.transform.localPosition = _glyphBasePosition + Vector3.up * (wave * GlyphBobHeight);
			}
		}

		private void ApplyAlpha()
		{
			SetAlpha(Frame, _alpha);
			SetAlpha(Fill, _alpha);
			SetAlpha(Pupil, _alpha);
			SetAlpha(Glyph, _alpha);

			if (Halo != null && _alpha < 1f)
			{
				SetAlpha(Halo, Halo.color.a * _alpha);
			}
		}

		private static void SetAlpha(SpriteRenderer spriteRenderer, float alpha)
		{
			if (spriteRenderer == null)
			{
				return;
			}

			Color color = spriteRenderer.color;
			color.a = alpha;
			spriteRenderer.color = color;
		}
	}
}

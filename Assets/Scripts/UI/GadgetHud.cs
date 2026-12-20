using Gadgets;
using GameManager;
using UnityEngine;
using UnityEngine.UI;

namespace UI
{
	// The HUD slot showing the selected gadget and how many of it are left.
	public class GadgetHud : MonoBehaviour
	{
		public Image Icon;
		public Text CountText;
		public Text NameText;
		public Sprite KnifeIcon;
		public Sprite SmokeBombIcon;
		public Sprite GrenadeIcon;

		public Color AvailableColor = Color.white;
		public Color EmptyColor = new Color(0.45f, 0.45f, 0.5f, 0.6f);

		#region Constants

		// The slot gives a little bounce when it changes
		private const float BounceScale = 1.18f;
		private const float BounceRecoverSpeed = 4f;

		#endregion

		private GadgetThrower _gadgetThrower;
		private float _bounce;

		private void Start()
		{
			GameObject player = GameObject.FindGameObjectWithTag(Tags.Player);
			_gadgetThrower = player != null ? player.GetComponent<GadgetThrower>() : null;

			if (_gadgetThrower == null)
			{
				gameObject.SetActive(false);
				return;
			}

			_gadgetThrower.OnGadgetsChanged += Refresh;
			Refresh();
			_bounce = 0f;
		}

		private void OnDestroy()
		{
			if (_gadgetThrower != null)
			{
				_gadgetThrower.OnGadgetsChanged -= Refresh;
			}
		}

		private void Update()
		{
			_bounce = Mathf.MoveTowards(_bounce, 0f, BounceRecoverSpeed * Time.unscaledDeltaTime);
			Icon.rectTransform.localScale = Vector3.one * Mathf.Lerp(1f, BounceScale, _bounce);
		}

		private void Refresh()
		{
			GadgetType gadget = _gadgetThrower.CurrentGadget;
			int count = _gadgetThrower.GetCount(gadget);

			Icon.sprite = gadget switch
			{
				GadgetType.Knife => KnifeIcon,
				GadgetType.SmokeBomb => SmokeBombIcon,
				_ => GrenadeIcon
			};
			Icon.color = count > 0 ? AvailableColor : EmptyColor;

			CountText.text = "\u00d7" + count;
			CountText.color = count > 0 ? AvailableColor : EmptyColor;

			if (NameText != null)
			{
				NameText.text = gadget switch
				{
					GadgetType.Knife => "Knives",
					GadgetType.SmokeBomb => "Smoke Bombs",
					_ => "Grenades"
				};
			}

			_bounce = 1f;
		}
	}
}

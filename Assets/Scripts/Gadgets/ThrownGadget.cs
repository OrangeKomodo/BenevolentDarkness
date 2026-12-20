using System.Collections.Generic;
using Player;
using UnityEngine;

namespace Gadgets
{
	// Anything the Player throws (knives, smoke bombs and grenades).
	// Every live one is tracked so a Quick Load can sweep them all away.
	public abstract class ThrownGadget : MonoBehaviour
	{
		private static readonly List<ThrownGadget> LiveGadgets = new List<ThrownGadget>();

		protected PlayerController Thrower { get; private set; }

		// How strongly gravity pulls on the gadget in flight (used to draw the aiming arc)
		public abstract float FlightGravityScale { get; }

		protected virtual void Awake()
		{
			LiveGadgets.Add(this);
		}

		protected virtual void OnDestroy()
		{
			LiveGadgets.Remove(this);
		}

		// Called right after the gadget is spawned to send it on its way.
		public virtual void Throw(Vector2 velocity, PlayerController thrower)
		{
			Thrower = thrower;
		}

		// Remove every thrown gadget from the level (they're hidden straight away and destroyed at the end of the frame).
		public static void ClearAll()
		{
			for (int gadgetIndex = LiveGadgets.Count - 1; gadgetIndex >= 0; gadgetIndex--)
			{
				ThrownGadget gadget = LiveGadgets[gadgetIndex];
				if (gadget == null)
				{
					continue;
				}

				gadget.gameObject.SetActive(false);
				Destroy(gadget.gameObject);
			}

			LiveGadgets.Clear();
		}
	}
}

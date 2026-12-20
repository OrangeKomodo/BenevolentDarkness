using GameManager;
using UnityEngine;

namespace Gadgets
{
	// Bursts into a smoke cloud when it lands (or when its fuse runs out mid-air).
	public class SmokeBomb : FusedGadget
	{
		public SmokeCloud SmokeCloudPrefab;
		// Raise the cloud's centre off the floor so it covers people standing in it
		public float CloudHeight = 1f;

		protected override void OnDetonate(Vector2 position)
		{
			AudioManager.Instance.PlaySound(SoundNames.SmokeBomb);
			if (SmokeCloudPrefab != null)
			{
				Instantiate(SmokeCloudPrefab, position + Vector2.up * CloudHeight, Quaternion.identity);
			}
		}
	}
}

using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Audio;

namespace GameManager
{
	public class AudioManager : Singleton<AudioManager>
	{
		[Header("SFX Assets")]
		public AudioMixerGroup SfxMixerGroup;
		[SerializeField] private Sound[] SfxClips;
		[Header("Music Assets")]
		public AudioMixerGroup MusicMixerGroup;
		[SerializeField] private Sound[] MusicClips;

		private readonly Dictionary<string, Sound> _sfxByName = new Dictionary<string, Sound>();

		// Set up the audio sources in Awake so other scripts can play sounds from their Start functions
		protected override void Awake()
		{
			base.Awake();

			// If this was a duplicate it's already been destroyed
			if (IsDuplicate)
			{
				return;
			}

			// Set up the SFX GameObject and create an AudioSource for each sound
			// Only these sounds may be played from within the game
			CreateSources("Audio_SFX_Clips", SfxClips, SfxMixerGroup);
			for (int clipIndex = 0; clipIndex < SfxClips.Length; ++clipIndex)
			{
				string clipName = SfxClips[clipIndex].ClipName;
				if (!string.IsNullOrWhiteSpace(clipName) && !_sfxByName.ContainsKey(clipName))
				{
					_sfxByName.Add(clipName, SfxClips[clipIndex]);
				}
			}

			// Set up the Music GameObject and create an AudioSource for each sound
			// These sounds may only be started by setting "PlayOnAwake" to True
			// TODO: Add this to a DontDestroyOnLoad scene and implement a method that changes the music when the scene changes
			CreateSources("Audio_Music_Clips", MusicClips, MusicMixerGroup);
		}

		private void CreateSources(string holderName, Sound[] sounds, AudioMixerGroup mixerGroup)
		{
			GameObject holder = new GameObject(holderName);
			holder.transform.SetParent(transform);

			for (int clipIndex = 0; clipIndex < sounds.Length; ++clipIndex)
			{
				Sound sound = sounds[clipIndex];
				sound.SetSource(mixerGroup, holder.AddComponent<AudioSource>());

				if (sound.PlayOnAwake)
				{
					sound.Play();
				}
			}
		}

		public void PlaySound(string clipName)
		{
			GetSfxSound(clipName)?.Play();
		}

		public void StopSound(string clipName)
		{
			GetSfxSound(clipName)?.Stop();
		}

		public void PauseSound(string clipName, bool pause)
		{
			GetSfxSound(clipName)?.Pause(pause);
		}

		private Sound GetSfxSound(string clipName)
		{
			if (string.IsNullOrWhiteSpace(clipName))
			{
				return null;
			}

			if (_sfxByName.TryGetValue(clipName, out Sound sound))
			{
				return sound;
			}

			//Debug.LogError("There is no SFX sound called: " + clipName);
			return null;
		}
	}
}

using GameManager;
using UnityEngine.UI;

namespace UI
{
	public class MissionFailedManagement : UserInterfaceInputWrapper
	{
		public Text CauseText;

		// Stop the alarm sound that may be playing on Mission Failure
		protected override void OnEnable()
		{
			base.OnEnable();
			
			if (AudioManager.Instance != null)
			{
				AudioManager.Instance.StopSound(SoundNames.Alarm);
			}
		}

		// Set the cause of Mission Failure text from the Morality System
		public void SetCause(int causeIndex)
		{
			CauseText.text = causeIndex switch
			{
				0 => "You Died!",
				_ => ""
			};
		}

		// Select Mission Failed Buttons
		protected override void SelectButton(int button)
		{
			switch (button)
			{
				case 0:
					RestartLevel();
					return;
				case 1:
					MainMenu();
					return;
				case 2:
					QuitGame();
					return;
			}
		}

		// Load last Quick Save (wired up to the Load Last Save button)
		public void LoadLastSave()
		{
			QuickSaveSystem.Instance.QuickLoadAll();
		}
	}
}

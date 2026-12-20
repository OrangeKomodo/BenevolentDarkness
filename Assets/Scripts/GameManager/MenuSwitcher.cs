using UnityEngine;
using UnityEngine.SceneManagement;

namespace GameManager
{
	public class MenuSwitcher : Singleton<MenuSwitcher>
	{
		public Transform Canvas;
		public int SelectedMenu = 0;

		private void Start()
		{
			Time.timeScale = 1f;

			// Other scenes can ask the Main Menu to open on a specific menu (see UserInterfaceInputWrapper)
			if (SceneManager.GetActiveScene().name.Equals(SceneNames.MainMenu))
			{
				LoadMenu(PlayerPrefs.GetInt(PrefsKeys.MainMenuSetting, MenuIndexes.TitleCard));
				PlayerPrefs.DeleteKey(PrefsKeys.MainMenuSetting);
				return;
			}

			LoadMenu(SelectedMenu);
		}

		// Enable only the given child of the Canvas
		public void LoadMenu(int newMenu)
		{
			SelectedMenu = newMenu;
			for (int menuIndex = 0; menuIndex < Canvas.childCount; ++menuIndex)
			{
				Canvas.GetChild(menuIndex).gameObject.SetActive(menuIndex == SelectedMenu);
			}
		}
	}
}

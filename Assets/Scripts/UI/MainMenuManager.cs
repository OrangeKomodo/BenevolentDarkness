using GameManager;

namespace UI
{
	public class MainMenuManager : UserInterfaceInputWrapper
	{
		// Select Main Menu Buttons
		protected override void SelectButton(int button)
		{
			base.SelectButton(button);

			switch (button)
			{
				case 0:
					LoadMenu(MenuIndexes.LevelSelect);
					return;
				case 1:
					LoadMenu(MenuIndexes.Credits);
					return;
				case 2:
					QuitGame();
					return;
			}
		}

		// Go back to Title Screen
		protected override void Exit()
		{
			base.Exit();
			
			LoadMenu(MenuIndexes.TitleCard);
		}
	}
}

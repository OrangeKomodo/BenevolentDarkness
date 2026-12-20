using System.Collections.Generic;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace GameManager
{
    public abstract class UserInterfaceInputWrapper : InputModeListener
    {
        public Button[] Buttons;
        public List<int> SpecialButtonIndexes = new List<int>();

        public Color Selected = Color.white;
        public Color NotSelected = Color.gray;
        public Color SpecialSelected = Color.white;
        public Color SpecialNotSelected = Color.gray;

        // How far the stick has to be pushed, and how long to wait between moves, when navigating the menu with a Gamepad
        private const float GamepadNavigationThreshold = 0.19f;
        private const float GamepadNavigationDelay = 0.2f;

        private int _activeButtonIndex = 0;
        private float _nextChangeTime;

        // Read the length directly - OnEnable (and so UpdateInputMode) runs before Start
        private int ButtonCount => Buttons == null ? 0 : Buttons.Length;

        // Use Update loop to handle common inputs
        protected virtual void Update()
        {
            if (UsingGamepad)
            {
                HandleGamepadInput();
            }

            if (Input.GetButtonDown("Jump"))
            {
                SelectButton(_activeButtonIndex);
            }

            if (Input.GetButtonDown("Cancel"))
            {
                Cancel();
            }

            if (Input.GetButtonDown("Exit"))
            {
                Exit();
            }
        }

        #region Overridable Functions

        // Called from Update to handle Gamepad input
        protected virtual void HandleGamepadInput()
        {
            // If there are no menu buttons, we don't care
            if (ButtonCount == 0)
            {
                return;
            }

            // Cycle through menu buttons and highlight the currently selected one
            float gamepadYAxis = -Input.GetAxis("Vertical");
            if (_nextChangeTime <= Time.realtimeSinceStartup && Mathf.Abs(gamepadYAxis) > GamepadNavigationThreshold)
            {
                PlayChangeSelectionSound();

                int step = gamepadYAxis > 0f ? 1 : -1;
                _activeButtonIndex = (_activeButtonIndex + step + ButtonCount) % ButtonCount;
                HighlightButton(_activeButtonIndex);

                _nextChangeTime = Time.realtimeSinceStartup + GamepadNavigationDelay;
            }
        }

        // Select Button overridable function
        protected virtual void SelectButton(int button)
        {
            PlaySelectSound();
        }

        // Cancel overridable function
        protected virtual void Cancel()
        {
            PlaySelectSound();
        }

        // Exit overridable function
        protected virtual void Exit()
        {
            PlaySelectSound();
        }

        #endregion
        
        #region Public Button Functions

        public void LoadMenu(int menuIndex)
        {
            PlaySelectSound();
            MenuSwitcher.Instance.LoadMenu(menuIndex);
        }

        public void LoadLevel(string levelName)
        {
            PlaySelectSound();
            SceneManager.LoadScene(levelName);
        }

        public void RestartLevel()
        {
            PlaySelectSound();
            SceneManager.LoadScene(SceneManager.GetActiveScene().name);
        }

        public void MainMenu()
        {
            PlaySelectSound();
            PlayerPrefs.SetInt(PrefsKeys.MainMenuSetting, MenuIndexes.MainMenu);
            SceneManager.LoadScene(SceneNames.MainMenu);
        }

        public void ToLevelSelect()
        {
            PlaySelectSound();
            PlayerPrefs.SetInt(PrefsKeys.MainMenuSetting, MenuIndexes.LevelSelect);
            SceneManager.LoadScene(SceneNames.MainMenu);
        }

        public void QuitGame()
        {
            PlaySelectSound();
            Application.Quit();
        }
        
        #endregion

        #region Helper Functions

        // Highlight the given button - use -1 to highlight all of them
        private void HighlightButton(int newButton)
        {
            for (int buttonIndex = 0; buttonIndex < ButtonCount; ++buttonIndex)
            {
                bool buttonIsSpecial = SpecialButtonIndexes.Contains(buttonIndex);
                Color selectedColor = buttonIsSpecial ? SpecialSelected : Selected;
                Color notSelectedColor = buttonIsSpecial ? SpecialNotSelected : NotSelected;

                bool isButton = newButton == -1 || newButton == buttonIndex;
                Buttons[buttonIndex].image.color = isButton ? selectedColor : notSelectedColor;
            }
        }

        private void PlayChangeSelectionSound() => AudioManager.Instance.PlaySound(SoundNames.Swish);

        private void PlaySelectSound() => AudioManager.Instance.PlaySound(SoundNames.Select);

        #endregion

        #region InputModeListener Functions

        // Update the Input Mode for the menus
        protected override void UpdateInputMode(InputManager.InputMode inputMode)
        {
            // If using Keyboard and Mouse, unlock the cursor and re-highlight the menu's buttons
            if (inputMode == InputManager.InputMode.Keyboard)
            {
                Cursor.lockState = CursorLockMode.None;
                Cursor.visible = true;
                HighlightButton(-1);

                return;
            }

            // If using Gamepad, lock the cursor and only highlight the active button
            if (inputMode == InputManager.InputMode.Gamepad)
            {
                Cursor.lockState = CursorLockMode.Locked;
                Cursor.visible = false;
                HighlightButton(_activeButtonIndex);

                return;
            }
        }

        #endregion
    }
}

using UnityEngine;

namespace Items
{
	public class ItemManager : MonoBehaviour
	{
		public MissionItem[] MissionItems;
		public Door[] Doors;
		public ButtonItem[] Buttons;
		public HidingPlace[] HidingPlaces;
		public TriggerArea[] TriggerAreas;

		private bool[] _missionItemsActive;
		private bool[] _doorsLocked;
		private bool[] _buttonsUsed;
		private bool[] _hidingPlacesHiding;
		private bool[] _triggerAreasTriggered;

		private void Awake()
		{
			_missionItemsActive = new bool[MissionItems.Length];
			_doorsLocked = new bool[Doors.Length];
			_buttonsUsed = new bool[Buttons.Length];
			_hidingPlacesHiding = new bool[HidingPlaces.Length];
			_triggerAreasTriggered = new bool[TriggerAreas.Length];
		}

		public void QuickSave()
		{
			for (int missionItemIndex = 0; missionItemIndex < MissionItems.Length; ++missionItemIndex)
			{
				_missionItemsActive[missionItemIndex] = MissionItems[missionItemIndex].gameObject.activeInHierarchy;
			}
			for (int doorIndex = 0; doorIndex < Doors.Length; ++doorIndex)
			{
				_doorsLocked[doorIndex] = Doors[doorIndex].Locked;
			}
			for (int buttonIndex = 0; buttonIndex < Buttons.Length; ++buttonIndex)
			{
				_buttonsUsed[buttonIndex] = Buttons[buttonIndex].Used;
			}
			for (int hidingPlaceIndex = 0; hidingPlaceIndex < HidingPlaces.Length; ++hidingPlaceIndex)
			{
				_hidingPlacesHiding[hidingPlaceIndex] = HidingPlaces[hidingPlaceIndex].IsHiding;
			}
			for (int triggerAreaIndex = 0; triggerAreaIndex < TriggerAreas.Length; ++triggerAreaIndex)
			{
				_triggerAreasTriggered[triggerAreaIndex] = TriggerAreas[triggerAreaIndex].Triggered;
			}
		}

		public void QuickLoad()
		{
			for (int missionItemIndex = 0; missionItemIndex < MissionItems.Length; ++missionItemIndex)
			{
				MissionItems[missionItemIndex].gameObject.SetActive(_missionItemsActive[missionItemIndex]);
			}
			for (int doorIndex = 0; doorIndex < Doors.Length; ++doorIndex)
			{
				Doors[doorIndex].Locked = _doorsLocked[doorIndex];
			}
			for (int buttonIndex = 0; buttonIndex < Buttons.Length; ++buttonIndex)
			{
				Buttons[buttonIndex].SetUsed(_buttonsUsed[buttonIndex]);
			}
			for (int hidingPlaceIndex = 0; hidingPlaceIndex < HidingPlaces.Length; ++hidingPlaceIndex)
			{
				HidingPlaces[hidingPlaceIndex].RestoreHiding(_hidingPlacesHiding[hidingPlaceIndex]);
			}
			for (int triggerAreaIndex = 0; triggerAreaIndex < TriggerAreas.Length; ++triggerAreaIndex)
			{
				TriggerAreas[triggerAreaIndex].Triggered = _triggerAreasTriggered[triggerAreaIndex];
			}
		}
	}
}

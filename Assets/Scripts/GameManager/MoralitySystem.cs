using UI;
using UnityEngine;

namespace GameManager
{
	public class MoralitySystem : Singleton<MoralitySystem>
	{
		[System.Serializable]
		public class StatsQuickSave
		{
			public int EnemiesKilled;
			public int TimesSpotted;
		}

		public int EnemiesKilled = 0;
		public int TimesSpotted = 0;

		private int _failureCauseIndex = 0;

		public int FailureCauseIndex
		{
			get => _failureCauseIndex;
			set
			{
				if (_failureCauseIndex == value)
				{
					return;
				}

				if (_missionFailedManagement != null)
				{
					_missionFailedManagement.SetCause(value);
				}

				_failureCauseIndex = value;
			}
		}

		private MissionFailedManagement _missionFailedManagement;
		private readonly StatsQuickSave _statsQuickSave = new StatsQuickSave();

		private void Start()
		{
			// The Mission Failed menu starts out disabled, so make sure inactive objects are included in the search
			_missionFailedManagement = FindAnyObjectByType<MissionFailedManagement>(FindObjectsInactive.Include);
		}

		public void QuickSave()
		{
			_statsQuickSave.EnemiesKilled = EnemiesKilled;
			_statsQuickSave.TimesSpotted = TimesSpotted;
		}

		public void QuickLoad()
		{
			EnemiesKilled = _statsQuickSave.EnemiesKilled;
			TimesSpotted = _statsQuickSave.TimesSpotted;
		}
	}
}

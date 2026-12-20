namespace GameManager
{
	public class ObjectiveSystem : Singleton<ObjectiveSystem>
	{
		public Objective[] Objectives;

		public void SetObjectiveStatus(int objectiveNumber, Objective.Status newStatus)
		{
			Objective objective = FindObjective(objectiveNumber);
			if (objective == null)
			{
				return;
			}

			objective.SetStatus(newStatus);

			if (newStatus != Objective.Status.Completed)
			{
				return;
			}

			// Activate the objectives that follow this one
			for (int nextIndex = 0; nextIndex < objective.NextObjectives.Length; nextIndex++)
			{
				Objective nextObjective = FindObjective(objective.NextObjectives[nextIndex]);
				if (nextObjective != null)
				{
					nextObjective.IsActive = true;
				}
			}

			objective.IsActive = false;
			//Debug.Log ("Objective " + objective.ObjectiveText + " completed!");
		}

		private Objective FindObjective(int objectiveNumber)
		{
			for (int objectiveIndex = 0; objectiveIndex < Objectives.Length; ++objectiveIndex)
			{
				if (Objectives[objectiveIndex].ObjectiveNumber == objectiveNumber)
				{
					return Objectives[objectiveIndex];
				}
			}

			return null;
		}
	}
}

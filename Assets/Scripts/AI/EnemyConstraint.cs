using System.Collections.Generic;
using UnityEngine;

namespace AI
{
	// Keeps Enemies from walking (or flying) past this point while they're inside its trigger.
	public abstract class EnemyConstraint : MonoBehaviour
	{
		public bool RightConstraint;

		private readonly List<Enemy> _constrainedEnemies = new List<Enemy>();

		// The name of the GameObject holding the Enemy component that this constraint applies to
		protected abstract string EnemyObjectName { get; }

		protected virtual void Update()
		{
			for (int enemyIndex = 0; enemyIndex < _constrainedEnemies.Count; ++enemyIndex)
			{
				Enemy constrainedEnemy = _constrainedEnemies[enemyIndex];
				Vector3 enemyPosition = constrainedEnemy.transform.position;

				bool pastConstraint = RightConstraint
					? enemyPosition.x > transform.position.x
					: enemyPosition.x < transform.position.x;

				if (pastConstraint)
				{
					constrainedEnemy.ConstrainEnemy(new Vector2(transform.position.x, enemyPosition.y));
				}
			}
		}

		protected virtual void OnTriggerEnter2D(Collider2D otherCollider)
		{
			Enemy enemy = GetConstrainableEnemy(otherCollider);
			if (enemy != null && !_constrainedEnemies.Contains(enemy))
			{
				_constrainedEnemies.Add(enemy);
			}
		}

		protected virtual void OnTriggerExit2D(Collider2D otherCollider)
		{
			Enemy enemy = GetConstrainableEnemy(otherCollider);
			if (enemy != null)
			{
				_constrainedEnemies.Remove(enemy);
			}
		}

		private Enemy GetConstrainableEnemy(Collider2D otherCollider)
		{
			return otherCollider.name.Equals(EnemyObjectName) ? otherCollider.GetComponent<Enemy>() : null;
		}
	}
}

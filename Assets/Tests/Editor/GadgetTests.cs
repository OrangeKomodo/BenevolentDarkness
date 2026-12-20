using System.Collections;
using System.Linq;
using AI;
using AI.Guard;
using Gadgets;
using GameManager;
using NUnit.Framework;
using Player;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Tests
{
	// Play-mode checks for the throwable gadgets, run against the real Level 1 scene.
	// They live in an Editor folder (Assembly-CSharp-Editor) so they can use the game's scripts directly;
	// each test enters Play Mode itself.
	public class GadgetTests
	{
		private const string LevelPath = "Assets/Scenes/Level 1.unity";
		private const string GrenadePath = "Assets/Prefabs/Gadgets/Grenade.prefab";
		private const string KnifePath = "Assets/Prefabs/Gadgets/Throwing Knife.prefab";
		private const string SmokeCloudPath = "Assets/Prefabs/Gadgets/Smoke Cloud.prefab";

		private static readonly int WallMask = LayerMask.GetMask("Walls", "Platforms", "Affected Platforms");

		#region Helpers

		private static IEnumerator LoadLevel()
		{
			EditorSceneManager.LoadSceneInPlayMode(LevelPath, new LoadSceneParameters(LoadSceneMode.Single));
			while (SceneManager.GetActiveScene().path != LevelPath || !SceneManager.GetActiveScene().isLoaded)
			{
				yield return null;
			}

			// Let every Start run and the opening Quick Save happen
			yield return WaitSeconds(0.5f);
		}

		private static IEnumerator WaitSeconds(float seconds)
		{
			float endTime = Time.time + seconds;
			while (Time.time < endTime)
			{
				yield return null;
			}
		}

		private static T Spawn<T>(string prefabPath, Vector2 position) where T : Component
		{
			T prefab = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPath).GetComponent<T>();
			return Object.Instantiate(prefab, position, Quaternion.identity);
		}

		private static PlayerController Player => Object.FindAnyObjectByType<PlayerController>();

		// An alive, unaware Guard with open floor around it (nothing solid within the given distance either side)
		private static Guard FindOpenGuard(float clearance)
		{
			return Object.FindObjectsByType<Guard>(FindObjectsSortMode.InstanceID)
				.Where(guard => guard.GetStatus() && guard.State == Guard.GuardState.Unaware)
				.FirstOrDefault(guard =>
				{
					Vector2 centre = guard.Collider.bounds.center;
					return !Physics2D.Raycast(centre, Vector2.left, clearance, WallMask)
						&& !Physics2D.Raycast(centre, Vector2.right, clearance, WallMask)
						&& !Physics2D.Raycast(centre, Vector2.up, 2f, WallMask);
				});
		}

		// Stop a Guard's own behavior (vision keeps reporting to it) so it holds still for the test.
		private static void Freeze(Guard guard)
		{
			guard.enabled = false;
			guard.RigidBody.linearVelocity = Vector2.zero;
			guard.RigidBody.constraints = RigidbodyConstraints2D.FreezeAll;
		}

		#endregion

		[UnityTest]
		public IEnumerator GrenadeLaunchesGuardUpwardAndLeavesThemUnharmed()
		{
			yield return new EnterPlayMode();
			yield return LoadLevel();

			Guard guard = FindOpenGuard(3f);
			Assert.IsNotNull(guard, "No suitable Guard in the level");

			float startY = guard.transform.position.y;
			int killsBefore = MoralitySystem.Instance.EnemiesKilled;

			// Set a grenade off right beside the Guard
			Grenade grenade = Spawn<Grenade>(GrenadePath, (Vector2)guard.Collider.bounds.center + Vector2.left * 0.8f);
			grenade.Detonate();
			yield return null;

			Assert.IsTrue(guard.IsLaunched, "The blast didn't launch the Guard");

			float highestY = startY;
			float giveUp = Time.time + 8f;
			while ((guard.IsLaunched || guard.IsDazed) && Time.time < giveUp)
			{
				highestY = Mathf.Max(highestY, guard.transform.position.y);
				yield return null;
			}

			Assert.Greater(highestY - startY, 1f, "The Guard wasn't thrown into the air");
			Assert.IsFalse(guard.IsLaunched, "The Guard never landed");
			Assert.IsTrue(guard.GetStatus(), "The Guard died");
			Assert.AreNotEqual(Guard.GuardState.Dead, guard.State);
			Assert.AreNotEqual(Guard.GuardState.Unconscious, guard.State);
			Assert.AreEqual(Guard.GuardState.Alerted, guard.State, "The Guard should search the blast area");
			Assert.AreEqual(killsBefore, MoralitySystem.Instance.EnemiesKilled);

			yield return new ExitPlayMode();
		}

		[UnityTest]
		public IEnumerator KnifeInTheBackKillsGuardAndCountsTheKill()
		{
			yield return new EnterPlayMode();
			yield return LoadLevel();

			Guard guard = FindOpenGuard(3f);
			Assert.IsNotNull(guard, "No suitable Guard in the level");
			Freeze(guard);

			int killsBefore = MoralitySystem.Instance.EnemiesKilled;

			// Throw from behind the Guard, flying the way it faces
			float facing = Mathf.Sign(guard.transform.localScale.x);
			Vector2 start = (Vector2)guard.Collider.bounds.center - new Vector2(facing * 2.5f, 0f);
			ThrowingKnife knife = Spawn<ThrowingKnife>(KnifePath, start);
			knife.Throw(new Vector2(facing * 24f, 0f), Player);

			float giveUp = Time.time + 2f;
			while (knife != null && Time.time < giveUp)
			{
				yield return null;
			}

			Assert.IsFalse(guard.GetStatus(), "The Guard survived a knife in the back");
			Assert.AreEqual(Guard.GuardState.Dead, guard.State);
			Assert.AreEqual(killsBefore + 1, MoralitySystem.Instance.EnemiesKilled, "The kill wasn't counted");

			yield return new ExitPlayMode();
		}

		[UnityTest]
		public IEnumerator KnifeFromTheFrontOnlyWoundsGuard()
		{
			yield return new EnterPlayMode();
			yield return LoadLevel();

			Guard guard = FindOpenGuard(3f);
			Assert.IsNotNull(guard, "No suitable Guard in the level");
			Freeze(guard);

			float facing = Mathf.Sign(guard.transform.localScale.x);
			Vector2 start = (Vector2)guard.Collider.bounds.center + new Vector2(facing * 2.5f, 0f);
			ThrowingKnife knife = Spawn<ThrowingKnife>(KnifePath, start);
			knife.Throw(new Vector2(-facing * 24f, 0f), Player);

			float giveUp = Time.time + 2f;
			while (knife != null && Time.time < giveUp)
			{
				yield return null;
			}

			// A knife that hits a body is destroyed at once (Unity-null, so not Assert.IsNull); one in a wall stays for 20 s
			Assert.IsTrue(knife == null, "The knife missed");
			Assert.IsTrue(guard.GetStatus(), "A knife to the front shouldn't be an instant kill");

			yield return new ExitPlayMode();
		}

		[UnityTest]
		public IEnumerator SmokeBlocksEnemyLineOfSightAndHidesPlayer()
		{
			yield return new EnterPlayMode();
			yield return LoadLevel();

			Guard guard = FindOpenGuard(5f);
			Assert.IsNotNull(guard, "No suitable Guard in the level");
			Freeze(guard);

			// Stand the Player in plain view in front of the Guard
			PlayerController player = Player;
			float facing = Mathf.Sign(guard.transform.localScale.x);
			Vector2 guardEye = guard.Collider.bounds.center;
			player.Rigidbody.position = guardEye + new Vector2(facing * 4f, 0f);
			player.Rigidbody.linearVelocity = Vector2.zero;
			yield return WaitSeconds(0.3f);

			Assert.IsTrue(guard.SeesPlayer, "The Guard should see the Player before the smoke");

			// A small cloud between them that touches neither
			SmokeCloud cloud = Spawn<SmokeCloud>(SmokeCloudPath, guardEye + new Vector2(facing * 2f, 0f));
			cloud.Radius = 1f;
			yield return WaitSeconds(0.6f);

			Assert.IsTrue(SmokeCloud.BlocksLineOfSight(guardEye, player.transform.position));
			Assert.IsFalse(guard.IsDazed, "The Guard is outside the smoke and shouldn't be confused");
			Assert.IsFalse(guard.SeesPlayer, "The Guard can still see the Player through the smoke");

			// Smoke engulfing the Player hides them completely
			cloud.transform.position = player.transform.position;
			yield return WaitSeconds(0.1f);
			Assert.IsTrue(player.InSmoke);
			Assert.AreEqual(0f, player.VisibilityFactor);

			yield return new ExitPlayMode();
		}

		[UnityTest]
		public IEnumerator QuickLoadRestoresGadgetCountsAndClearsThrownGadgets()
		{
			yield return new EnterPlayMode();
			yield return LoadLevel();

			GadgetThrower thrower = Player.GetComponent<GadgetThrower>();
			Assert.IsNotNull(thrower, "The Player has no GadgetThrower");
			int knivesAtSave = thrower.GetCount(GadgetType.Knife);
			Assert.AreEqual(thrower.KnifeCount, knivesAtSave);

			thrower.SelectGadget(GadgetType.SmokeBomb);
			ThrownGadget smokeBomb = thrower.ThrowCurrentGadget(new Vector2(0f, 6f));
			thrower.SelectGadget(GadgetType.Knife);
			thrower.ThrowCurrentGadget(new Vector2(10f, 0f));
			Assert.IsNotNull(smokeBomb);
			Assert.AreEqual(knivesAtSave - 1, thrower.GetCount(GadgetType.Knife));
			Assert.AreEqual(thrower.SmokeBombCount - 1, thrower.GetCount(GadgetType.SmokeBomb));

			QuickSaveSystem.Instance.QuickLoadAll();
			yield return null;

			Assert.AreEqual(knivesAtSave, thrower.GetCount(GadgetType.Knife));
			Assert.AreEqual(thrower.SmokeBombCount, thrower.GetCount(GadgetType.SmokeBomb));
			Assert.IsTrue(smokeBomb == null, "Thrown gadgets should be cleared by a Quick Load");
			Assert.AreEqual(0, Object.FindObjectsByType<ThrownGadget>(FindObjectsSortMode.None).Length);
			Assert.AreEqual(0, Object.FindObjectsByType<SmokeCloud>(FindObjectsSortMode.None).Length);

			yield return new ExitPlayMode();
		}
	}
}

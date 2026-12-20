using System.Collections.Generic;
using AI;
using UnityEngine;

namespace Gadgets
{
	// A cloud of smoke from a smoke bomb. For a few seconds nobody can see into, out of or through it:
	// Enemies inside are left confused and the Player inside is hidden.
	public class SmokeCloud : MonoBehaviour
	{
		public float Radius = 3f;
		public float Duration = 7f;
		public LayerMask WhatAreEnemies;

		[Header("Look")]
		public Sprite[] PuffSprites;
		public int PuffCount = 16;
		public int SortingOrder = 6;
		public Color PuffColor = Color.white;

		#region Constants

		// The cloud billows out over this long, and thins away over the last part of its life
		private const float GrowTime = 0.45f;
		private const float FadeTime = 1.5f;
		// It stops blocking sight once it has thinned out this much
		private const float BlocksSightAboveDensity = 0.35f;
		// Enemies stay confused for this long after leaving the smoke (refreshed every frame they're inside)
		private const float ConfusionTime = 0.75f;

		private const float PuffDriftSpeed = 0.12f;
		private const float PuffBobAmount = 0.08f;
		private const float PuffMinScale = 0.75f;
		private const float PuffMaxScale = 1.25f;

		#endregion

		private static readonly List<SmokeCloud> ActiveClouds = new List<SmokeCloud>();

		private float _spawnTime;
		private Transform[] _puffs;
		private SpriteRenderer[] _puffRenderers;
		private Vector2[] _puffOffsets;
		private float[] _puffScales;
		private float[] _puffPhases;
		private readonly List<Collider2D> _collidersInside = new List<Collider2D>();
		private ContactFilter2D _enemyFilter;

		// 0 while forming, 1 at full thickness, back down to 0 as it fades
		public float Density
		{
			get
			{
				float age = Time.time - _spawnTime;
				float grow = Mathf.Clamp01(age / GrowTime);
				float fade = Mathf.Clamp01((Duration - age) / FadeTime);
				return Mathf.Min(grow, fade);
			}
		}

		// How far the smoke currently reaches (it billows out from the centre)
		public float CurrentRadius => Radius * Mathf.Clamp01((Time.time - _spawnTime) / GrowTime);

		private bool BlocksSight => Density > BlocksSightAboveDensity;

		#region Static Queries

		// Whether the given point is inside any thick smoke.
		public static bool Contains(Vector2 point)
		{
			for (int cloudIndex = 0; cloudIndex < ActiveClouds.Count; cloudIndex++)
			{
				SmokeCloud cloud = ActiveClouds[cloudIndex];
				float radius = cloud.CurrentRadius;
				if (cloud.BlocksSight && ((Vector2)cloud.transform.position - point).sqrMagnitude <= radius * radius)
				{
					return true;
				}
			}

			return false;
		}

		// Whether any thick smoke lies on the line between the two points.
		public static bool BlocksLineOfSight(Vector2 from, Vector2 to)
		{
			for (int cloudIndex = 0; cloudIndex < ActiveClouds.Count; cloudIndex++)
			{
				SmokeCloud cloud = ActiveClouds[cloudIndex];
				if (!cloud.BlocksSight)
				{
					continue;
				}

				float radius = cloud.CurrentRadius;
				if (DistanceToSegment(cloud.transform.position, from, to) <= radius)
				{
					return true;
				}
			}

			return false;
		}

		// Remove every smoke cloud from the level.
		public static void ClearAll()
		{
			for (int cloudIndex = ActiveClouds.Count - 1; cloudIndex >= 0; cloudIndex--)
			{
				if (ActiveClouds[cloudIndex] != null)
				{
					ActiveClouds[cloudIndex].gameObject.SetActive(false);
					Destroy(ActiveClouds[cloudIndex].gameObject);
				}
			}

			ActiveClouds.Clear();
		}

		private static float DistanceToSegment(Vector2 point, Vector2 segmentStart, Vector2 segmentEnd)
		{
			Vector2 segment = segmentEnd - segmentStart;
			float lengthSquared = segment.sqrMagnitude;
			if (lengthSquared < Mathf.Epsilon)
			{
				return Vector2.Distance(point, segmentStart);
			}

			float t = Mathf.Clamp01(Vector2.Dot(point - segmentStart, segment) / lengthSquared);
			return Vector2.Distance(point, segmentStart + segment * t);
		}

		#endregion

		#region Lifetime Functions

		private void Awake()
		{
			_spawnTime = Time.time;
			ActiveClouds.Add(this);

			_enemyFilter = new ContactFilter2D { useTriggers = false };
			_enemyFilter.SetLayerMask(WhatAreEnemies);

			CreatePuffs();
		}

		private void OnDestroy()
		{
			ActiveClouds.Remove(this);
		}

		private void Update()
		{
			if (Time.time - _spawnTime >= Duration)
			{
				Destroy(gameObject);
				return;
			}

			ConfuseEnemiesInside();
			AnimatePuffs();
		}

		private void ConfuseEnemiesInside()
		{
			if (!BlocksSight)
			{
				return;
			}

			int colliderCount = Physics2D.OverlapCircle(transform.position, CurrentRadius, _enemyFilter, _collidersInside);
			for (int colliderIndex = 0; colliderIndex < colliderCount; colliderIndex++)
			{
				Enemy enemy = _collidersInside[colliderIndex].GetComponent<Enemy>();
				if (enemy != null)
				{
					enemy.Daze(ConfusionTime);
				}
			}
		}

		#endregion

		#region Visual Functions

		// Scatter puffs of smoke around the cloud (seeded from the spawn spot so every cloud looks a little different)
		private void CreatePuffs()
		{
			if (PuffSprites == null || PuffSprites.Length == 0)
			{
				return;
			}

			Random.State previousState = Random.state;
			Random.InitState(Mathf.RoundToInt(transform.position.x * 73f + transform.position.y * 151f));

			_puffs = new Transform[PuffCount];
			_puffRenderers = new SpriteRenderer[PuffCount];
			_puffOffsets = new Vector2[PuffCount];
			_puffScales = new float[PuffCount];
			_puffPhases = new float[PuffCount];

			for (int puffIndex = 0; puffIndex < PuffCount; puffIndex++)
			{
				GameObject puff = new GameObject("Puff " + puffIndex);
				puff.transform.SetParent(transform, false);

				SpriteRenderer puffRenderer = puff.AddComponent<SpriteRenderer>();
				puffRenderer.sprite = PuffSprites[puffIndex % PuffSprites.Length];
				puffRenderer.sortingOrder = SortingOrder + puffIndex % 2;
				puffRenderer.flipX = Random.value < 0.5f;
				puffRenderer.flipY = Random.value < 0.3f;

				// Denser towards the middle, flattened a little so it hugs the floor
				Vector2 offset = Random.insideUnitCircle * (Radius * 0.75f);
				offset.y *= 0.8f;

				_puffs[puffIndex] = puff.transform;
				_puffRenderers[puffIndex] = puffRenderer;
				_puffOffsets[puffIndex] = offset;
				_puffScales[puffIndex] = Random.Range(PuffMinScale, PuffMaxScale);
				_puffPhases[puffIndex] = Random.value * Mathf.PI * 2f;
			}

			Random.state = previousState;
			AnimatePuffs();
		}

		private void AnimatePuffs()
		{
			if (_puffs == null)
			{
				return;
			}

			float age = Time.time - _spawnTime;
			float spread = Mathf.Clamp01(age / GrowTime);
			float density = Density;

			for (int puffIndex = 0; puffIndex < _puffs.Length; puffIndex++)
			{
				float phase = _puffPhases[puffIndex];
				Vector2 drift = _puffOffsets[puffIndex].normalized * (PuffDriftSpeed * age)
					+ new Vector2(Mathf.Sin(age * 0.9f + phase), Mathf.Cos(age * 0.7f + phase)) * PuffBobAmount;

				_puffs[puffIndex].localPosition = _puffOffsets[puffIndex] * spread + drift;
				_puffs[puffIndex].localScale = Vector3.one * (_puffScales[puffIndex] * Mathf.Lerp(0.4f, 1f, spread));

				Color color = PuffColor;
				color.a *= density;
				_puffRenderers[puffIndex].color = color;
			}
		}

		#endregion
	}
}

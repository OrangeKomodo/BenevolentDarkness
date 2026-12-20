using AI.Guard;
using DamageSystem;
using GameManager;
using UnityEngine;

namespace Player
{
	public class PlayerAttack : MonoBehaviour
	{
		public int Damage;

		public Transform AttackPos;
		public float AttackRange;

		public float AttackCooldown;
		public LayerMask WhatAreEnemies;

		private PlayerController _playerController;

		private float _currentAttackCooldown;
		private bool _seesBackside = false;

		private bool _attackButtonPressed = true;

		// The Attack axis counts as pressed when fully held, and as released once it drops back below the release threshold
		private const float AttackPressedThreshold = 1f;
		private const float AttackReleasedThreshold = 0.8f;

		private void Start()
		{
			_playerController = GetComponent<PlayerController>();
		}

		private void Update()
		{
			HandleAttack();
			
			HandleAttackCooldown();

			HandleAttackButtonReleased();
		}

		private void HandleAttack()
		{
			if (!_playerController.CanAttack)
			{
				return;
			}

			CheckForBackside();

			PerformAttack();
		}

		private void CheckForBackside()
		{
			// Calculate the raycast to check for a Backside
			Vector2 playerPosition = transform.position;
			Vector2 attackDirection = transform.right * Mathf.Sign(transform.localScale.x);

			//Draw and perform the raycast
			Debug.DrawRay(playerPosition, attackDirection * AttackRange, Color.magenta);
			RaycastHit2D playerRayHit = Physics2D.Raycast(playerPosition, attackDirection, AttackRange, WhatAreEnemies);

			// Negative check for the Backside
			if (playerRayHit.collider == null || !playerRayHit.collider.name.Equals(ObjectNames.Backside))
			{
				// If the Backside isn't seen when it previously was, unload the Attack Icons
				if (_seesBackside)
				{
					_playerController.LoadAttackIcons(false);
					_seesBackside = false;
				}

				return;
			}

			// If the Backside is seen when it previously wasn't, load the Attack Icons
			if (!_seesBackside)
			{
				_playerController.LoadAttackIcons(true);
				_seesBackside = true;
			}

			// Handle player subduing the enemy
			Guard guard = playerRayHit.collider.GetComponentInParent<Guard>();
			if (Input.GetButtonDown("Subdue") && guard != null)
			{
				_playerController.PlaySound(SoundNames.Swipe);
				guard.OnGuardUnconscious();
				_playerController.Attack(1);

				return;
			}

			// Handle player attacking the enemy
			// NOTE: It's purposeful that this attack ignores the cooldown. If the player has the enemy's backside, it should be a free kill.
			LivingEntity target = playerRayHit.collider.GetComponentInParent<LivingEntity>();
			if (Input.GetAxis("Attack") >= AttackPressedThreshold && target != null)
			{
				_playerController.PlaySound(SoundNames.Swipe);
				target.TakeHit(LivingEntity.InstantKillDamage);
				_playerController.Attack(0);
				_attackButtonPressed = false;
				_currentAttackCooldown = AttackCooldown;
			}
		}

		private void HandleAttackCooldown()
		{
			// Handle ticking down the attack cooldown
			if (_currentAttackCooldown <= 0f)
			{
				return;
			}
			
			_currentAttackCooldown -= Time.deltaTime;
		}

		private void HandleAttackButtonReleased()
		{
			// If the Attack button is fully pressed, record it
			float attackAxis = Input.GetAxis("Attack");
			if (attackAxis >= AttackPressedThreshold)
			{
				_attackButtonPressed = true;
				return;
			}
			
			// If the Attack button is a good deal un-pressed, reset the variable
			if (attackAxis <= AttackReleasedThreshold)
			{
				_attackButtonPressed = false;
			}
		}

		private void PerformAttack()
		{
			// Check if the attack button is active
			if (Input.GetAxis("Attack") < AttackPressedThreshold)
			{
				return;
			}

			// Check if the cooldown has expired
			if (_currentAttackCooldown > 0f)
			{
				return;
			}
			
			// Check if the button was released since last attack was consummated
			if (_attackButtonPressed)
			{
				return;
			}
			
			// Find enemy colliders in attack area
			Collider2D[] enemiesToDamage = Physics2D.OverlapCircleAll(AttackPos.position, AttackRange, WhatAreEnemies);
			
			// Iterate through the colliders and apply damage
			for (int enemyColliderIndex = 0; enemyColliderIndex < enemiesToDamage.Length; enemyColliderIndex++)
			{
				// Ignore the Backside and Player colliders that might be found in the list
				Collider2D enemyCollider = enemiesToDamage[enemyColliderIndex];
				if (enemyCollider.name.Equals(ObjectNames.Backside) || enemyCollider.name.Equals(ObjectNames.Player))
				{
					continue;
				}

				LivingEntity enemy = enemyCollider.GetComponent<LivingEntity>();
				if (enemy != null)
				{
					enemy.TakeHit(Damage);
				}
			}
			
			// Perform attack audio and animations
			_playerController.PlaySound(SoundNames.Swipe);
			_playerController.Attack(0);
			
			// Set attack limiters
			_currentAttackCooldown = AttackCooldown;
			_attackButtonPressed = true;
		}
	}
}

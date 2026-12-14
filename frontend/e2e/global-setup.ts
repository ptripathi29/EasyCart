import { seedE2eDatabase } from './helpers/db';

/**
 * Ensures easycart_test_db is migrated and seeded before the suite.
 * The Python helper refuses to touch easycart_db.
 */
async function globalSetup(): Promise<void> {
  seedE2eDatabase();
}

export default globalSetup;

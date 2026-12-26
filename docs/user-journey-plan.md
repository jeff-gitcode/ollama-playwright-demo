Best Practices: Writing User Journey E2E Tests with Playwright in the SDLC

For an AI-assisted Software Development Life Cycle (SDLC), my recommendation is to treat user journeys as testable business requirements, not simply automate UI interactions after development.

The ideal approach is:

Requirements → User Journey → Acceptance Criteria → Test Scenarios → Playwright Implementation → CI/CD → Evidence → Release

1\. Recommended SDLC workflow
SDLC Phase	Activity	Deliverable	Responsible
1\. Requirements	Understand business requirements	User stories	BA / PO
2. Journey Design	Identify complete user workflows	User journey document	BA / QA
3. Acceptance Criteria	Define expected outcomes	Given/When/Then	BA / QA
4. Test Planning	Identify positive, negative and edge cases	Test scenarios	QA
5. Development	Implement application features	Application code	Developer
6. Test Automation	Implement Playwright tests	.spec.ts files	QA / Developer
7. Validation	Execute E2E tests	Test results	QA
8. Evidence	Capture traces, screenshots and reports	Test evidence	Automation
9. CI/CD	Execute tests automatically	Pipeline results	DevOps
10. Release	Review coverage and failures	Release decision	Team

Key principle: Design user journeys and acceptance criteria before implementation. Automate them alongside feature development.

2. Define the user journey first

Example: Todo Application

User Journey: Create and Complete a Todo

Journey ID: UJ-001

Business Goal: A user can create a task and mark it as completed.

Actor: Authenticated user

Preconditions:

User account exists.
User is authenticated.
Application is available.
Journey steps
Step	User Action	Expected Result
1	Open Todo application	Todo dashboard appears
2	Click Add Todo	Input form appears
3	Enter task description	Task description accepted
4	Click Save	Task appears in list
5	Mark task completed	Task status changes
6	Refresh page	Completed status persists
Acceptance criteria
Feature: Todo Management

Scenario: Create and complete a Todo
  Given the user is authenticated
  And the user opens the Todo dashboard
  When the user creates a Todo named "Buy groceries"
  Then the Todo should appear in the list
  When the user marks the Todo as completed
  Then the Todo should display completed status
  And the completed status should persist after refresh


This becomes the contract for the E2E test.

3. Convert the journey into Playwright

Example using TypeScript:

import { test, expect } from '@playwright/test';

test.describe('UJ-001: Todo Management', () =&gt; {

  test('user can create and complete a Todo', async ({ page }) =&gt; {

    const todoName = \`Buy groceries ${Date.now()}\`;

    await test.step('Open Todo dashboard', async () =&gt; {
      await page.goto('/todos');

      await expect(
        page.getByRole('heading', { name: 'My Todos' })
      ).toBeVisible();
    });

    await test.step('Create Todo', async () =&gt; {
      await page.getByRole('button', {
        name: 'Add Todo'
      }).click();

      await page.getByLabel('Task name').fill(todoName);

      await page.getByRole('button', {
        name: 'Save'
      }).click();

      await expect(
        page.getByText(todoName)
      ).toBeVisible();
    });

    await test.step('Complete Todo', async () =&gt; {
      const todo = page.getByRole('listitem')
        .filter({ hasText: todoName });

      await todo.getByRole('checkbox').check();

      await expect(
        todo.getByRole('checkbox')
      ).toBeChecked();
    });

    await test.step('Verify persistence', async () =&gt; {
      await page.reload();

      const todo = page.getByRole('listitem')
        .filter({ hasText: todoName });

      await expect(
        todo.getByRole('checkbox')
      ).toBeChecked();
    });

  });

});


This example assumes the application exposes the specified accessible labels and that authentication is handled by test setup.

Playwright recommends testing user-visible behavior, using accessible locators and isolating tests. Its assertions automatically retry while waiting for expected conditions.

4. Recommended test architecture

For a maintainable enterprise project:

tests/
├── journeys/
│   ├── authentication/
│   │   └── login.spec.ts
│   ├── todo/
│   │   ├── create-todo.spec.ts
│   │   ├── complete-todo.spec.ts
│   │   └── delete-todo.spec.ts
│   └── checkout/
│       └── checkout.spec.ts
│
├── pages/
│   ├── LoginPage.ts
│   └── TodoPage.ts
│
├── fixtures/
│   └── test-fixtures.ts
│
├── data/
│   └── todo-data.ts
│
├── helpers/
│   └── api-client.ts
│
└── playwright.config.ts

docs/
├── requirements/
├── user-journeys/
├── acceptance-criteria/
└── test-matrix/

Architectural recommendations
Journey-based tests: Organize tests around business workflows.
Page objects: Encapsulate reusable UI interactions without hiding business assertions.
API setup: Create test prerequisites through APIs when appropriate.
Independent tests: Never depend on another test running first.
Deterministic data: Use unique records and controlled test environments.
Clear assertions: Verify business outcomes, not just successful clicks.

Playwright's official guidance emphasizes isolation and controlling test data.

5. Integrate Playwright into CI/CD

I recommend three test execution levels.

Pipeline	Tests	Purpose
Pull Request	Critical smoke journeys	Prevent major regressions
Main Branch	Full E2E regression	Validate integrated functionality
Pre-release	Critical business journeys across target browsers	Release confidence

Example configuration:

import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './tests/journeys',

  fullyParallel: true,

  forbidOnly: !!process.env.CI,

  retries: process.env.CI ? 2 : 0,

  workers: process.env.CI ? 1 : undefined,

  reporter: \[
    \['html', { open: 'never' }\],
    \['junit', { outputFile: 'results.xml' }\]
  \],

  use: {
    baseURL: process.env.BASE\_URL || 'http://localhost:3000',

    trace: 'on-first-retry',

    screenshot: 'only-on-failure',

    video: 'retain-on-failure'
  },

  projects: \[
    {
      name: 'chromium',
      use: { ...devices\['Desktop Chrome'\] }
    }
  \]
});


Playwright supports CI execution, retries, HTML reporting, browser projects and trace collection. Its CI documentation recommends one worker as a stability-oriented default.

Important: A test that passes only after retry should be investigated, not silently treated as fully reliable. Playwright distinguishes passed, flaky and failed tests.

6. Evidence and traceability

For an AI-native SDLC, I strongly recommend connecting every E2E test to its original business requirement.

Traceability matrix
Requirement	Journey	Test	Evidence
REQ-001	UJ-001	create-todo.spec.ts	Playwright report
REQ-002	UJ-002	complete-todo.spec.ts	Trace
REQ-003	UJ-003	delete-todo.spec.ts	Screenshot

Each test execution should produce:

Pass/fail status
Test execution time
Failure details
Screenshots on failure
Browser traces
Video on failure
CI pipeline reference

My recommendation is to publish these as CI artifacts and retain the requirement-to-test mapping.

7. Best practices for AI-assisted development

Since you're exploring Claude Code, AI agents and automated SDLC workflows, I recommend introducing explicit human approval gates.

Stage	AI Responsibility	Human Responsibility
Requirements	Analyze requirements	Approve requirements
Journey Design	Generate user journeys	Validate business flows
Acceptance Criteria	Generate scenarios	Approve expected behavior
Test Generation	Generate Playwright tests	Review coverage and assertions
Execution	Run tests and collect evidence	Investigate ambiguous failures
Remediation	Propose fixes	Review changes
Release	Summarize quality evidence	Approve release
Suggested AI workflow

Agent 1: Requirements Analyst

Extract user stories.
Identify business rules.
Produce acceptance criteria.

Agent 2: Test Designer

Generate user journeys.
Identify positive and negative scenarios.
Produce a test coverage matrix.

Agent 3: Playwright Engineer

Implement tests.
Create reusable fixtures.
Configure test execution.

Agent 4: Test Validator

Execute tests.
Analyze failures.
Collect evidence.
Check acceptance criteria coverage.

Human approval

Verify the tests actually represent intended business behavior.
Approve release readiness.

A particularly important rule: AI must not change acceptance criteria merely to make failing tests pass.

8. Definition of Done (DoD)

I recommend the following release checklist:

Check	Required
User journey documented	✅
Acceptance criteria approved	✅
Positive scenarios tested	✅
Negative scenarios tested where applicable	✅
Critical E2E tests passing	✅
Tests independent and repeatable	✅
No unresolved critical defects	✅
CI pipeline successful	✅
Evidence captured	✅
Requirements traceability complete	✅
Human review completed	✅
My final recommendation

For your AI-native SDLC, use this approach:

Requirements-first: Establish what the user needs.
Journey-driven: Describe complete business workflows.
Acceptance-criteria-driven: Define observable success conditions.
Playwright automation: Convert approved scenarios into executable tests.
Evidence-driven: Capture results, traces and failure diagnostics.
Human-governed: Require approval for business expectations and release decisions.

The most important principle:

Don't start by asking AI to write Playwright tests. Start by asking AI to understand the business requirement, define the user journey, and establish measurable acceptance criteria. Then generate Playwright tests from those approved artifacts.

This creates a traceable relationship between business requirements, implementation, automated tests and release evidence.
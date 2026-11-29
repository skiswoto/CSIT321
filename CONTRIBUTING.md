# Contributing

You only need a web browser. Every change goes through a **pull request** (a request to add your change), which Shawn reviews before it joins the main code. You cannot break `main`: GitHub blocks changes that have not been reviewed or that fail the tests.

Work only in the files your issue names. If you think something else needs changing, say so in a comment on the issue.

## Change a file

1. Open the file on GitHub and click the **pencil** icon (Edit this file).
2. Make your change.
3. Click **Commit changes…**.
4. Write one short line saying what you changed, for example "Add SB-08 fix advice".
5. Choose **Create a new branch for this commit and start a pull request**. Give the branch a short name, such as `yeeren/sb08-template`.
6. Click **Propose changes**, then **Create pull request**. In the description, write `Closes #` followed by your issue number.

To change more files on the same pull request, open each file **on your branch** (pick it in the branch menu at the top left), edit, and choose **Commit directly to the `your-branch` branch**.

## Add a new file or an Android Studio project

1. Go to the folder the file belongs in (for example `testapps/`).
2. Click **Add file > Upload files**, or **Add file > Create new file** for a single text file.
3. Drag in the files or folders. For an Android Studio project, upload the project folder but leave out `build/`, `.gradle/`, `.idea/` and `local.properties`. Never upload an `.apk` file.
4. Choose **Create a new branch for this commit and start a pull request**, as above.

## Read the check

On your pull request page, GitHub runs the tests automatically within a few minutes.

- **Green tick:** all tests passed.
- **Red cross:** a test failed. Click **Details** next to it, then the step marked with a cross, and read the lines that start with `FAILED` or `assert`. They name the test and what went wrong. Fix the file on your branch, commit, and the tests run again.
- **Yellow dot:** still running. Wait and refresh.

A pull request can only be merged with a green tick and Shawn's approval.

## Reply to review comments

Shawn may leave comments on lines of your change.

1. Open the **Files changed** tab to see each comment beside its line.
2. Make the change on your branch (as above), or reply to the comment to ask a question or explain your choice.
3. Click **Resolve conversation** once a comment is dealt with.
4. When you have answered everything, click **Re-request review** (the arrows next to Shawn's name, top right).

Once Shawn approves and merges, your change is in `main` and the issue closes. Delete the branch when GitHub offers.

## Writing style

UK spelling. No em dashes. Plain, specific words.

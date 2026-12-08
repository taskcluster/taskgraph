run-task
========

`run-task`_ is a script in the Docker images provided by Taskgraph. It wraps a
task's command and handles setup such as cloning repositories, fetching
artifacts and installing Python requirements.

.. _run-task: https://github.com/taskcluster/taskgraph/blob/main/src/taskgraph/run-task/run-task

.. _run-task-secrets:

Secrets
-------

``run-task`` can fetch secrets before it clones anything, so the checkout and
the task can both use them. List them as JSON in ``RUN_TASK_SECRETS``:

.. code-block:: yaml

   payload:
       env:
           RUN_TASK_SECRETS:
               $json:
                   - type: github-repo-token
                     app: read
                     repo: https://github.com/myorg/myrepo
                   - type: secret
                     name: project/myproject/level-3/deploy
                     key: token
                     env: DEPLOY_TOKEN

Each entry has a ``type``, which decides its other keys. An unknown ``type`` or
key, or invalid JSON, fails the task. A variable that is already set is never
replaced.

Rather than setting ``RUN_TASK_SECRETS`` by hand, tasks using the
:mod:`~taskgraph.transforms.run` transforms can list secrets in their
``secrets`` key. See :doc:`/howto/use-secrets`.

github-repo-token
~~~~~~~~~~~~~~~~~

Asks Taskcluster's auth service for an installation token of the GitHub App
``app``, scoped to ``repo``. Its keys are:

``app`` (required)
   The name of the GitHub App registered with Taskcluster.
``repo`` (required)
   The GitHub repository the token is for.
``permissions``
   The token's permissions. Defaults to ``{"contents": "read"}``.
``env``
   The environment variable to export the token in. Defaults to
   ``GITHUB_TOKEN``.

``run-task`` also keeps the token for its own GitHub requests, and clones and
fetches github.com repositories over HTTPS with it, so a task can check out a
private repository. The task needs the ``taskclusterProxy`` feature and an
``auth:github-repo-token:<app>/<owner>/<repo>:<permission>:<level>`` scope for
each permission. If a request fails, for example because a pull request from a
fork lacks the scope, ``run-task`` logs a warning and carries on without the
token. The same happens when the auth service rejects the request, such as for
an unknown ``app`` or invalid ``permissions``. A ``repo`` that isn't on GitHub
fails the task. Installation tokens expire after an hour.

secret
~~~~~~

Fetches a secret from Taskcluster's secrets service. Its keys are:

``name`` (required)
   The name of the secret.
``env``
   The environment variable to export the secret in.
``file``
   The file to write the secret to. Relative paths are relative to the
   task's working directory. Missing parent directories are created, and on
   POSIX systems only the task's user can read the file. An existing file is
   never replaced.
``key``
   A key of the secret to export, rather than the whole secret. Dots select
   keys of nested objects, so ``foo.bar`` exports ``secret["foo"]["bar"]``.

Exactly one of ``env`` or ``file`` is required. A string value is written as
is, and any other value as JSON. If the variable is already set or the file
already exists, the secret isn't fetched. The task needs
the ``taskclusterProxy`` feature and a ``secrets:get:<name>`` scope. Unlike
``github-repo-token``, a failure to fetch the secret, or a missing ``key``,
fails the task.

.. _run-task-max-run-time:

Tasks about to exceed their maxRunTime
--------------------------------------

A worker kills a task that exceeds its ``maxRunTime``, which leaves the task's
processes no time to flush their logs. For tasks that set
``TASKCLUSTER_MAX_RUN_TIME``, as the :mod:`~taskgraph.transforms.task`
transforms do, ``run-task`` warns the task's processes 5% of ``maxRunTime``
before that, and at most 60 seconds before.

On POSIX systems, ``run-task`` sends ``SIGTERM`` to the task's processes. It
then exits with code 1 once its command has exited, and doesn't start any
further command.

Windows has no ``SIGTERM``. There, ``run-task`` sets ``RUN_TASK_ABORT_TIME`` in
the environment of the task's processes, to the Unix time, in seconds, at which
they should stop by themselves. A command that is still running at that time
keeps its exit code, and ``run-task`` doesn't start any further command.

.. _run-task-base-revisions:

GitHub base revisions
---------------------

GitHub often reports the wrong base revision: the null revision for a new
branch, the orphaned old tip for a force push, and the target's current tip for
a pull request. For a GitHub git checkout that sets ``<PREFIX>_HEAD_REV`` and
either ``<PREFIX>_BASE_REV`` or ``<PREFIX>_BASE_REF``, ``run-task`` uses GitHub's
compare API to find the right base. It then fetches that commit and exports it
as ``<PREFIX>_BASE_REV``. The requests are authenticated with a
``github-repo-token`` for the repository from :ref:`run-task-secrets` if there
is one, or else with ``GITHUB_TOKEN`` if it is set. If the lookup fails, the
reported base is kept.

Every task that sets ``<PREFIX>_BASE_REV`` or ``<PREFIX>_BASE_REF`` on a GitHub
repository makes these compare requests implicitly.

# Native Lenovo deployment

The platform and collector run as enabled systemd services. The platform uses a dedicated account without SSH keys and listens only on loopback. The collector uses Lenovo locally and reuses the existing authorized peer identity for Homeserveer; no key is copied from Windows.

The collector configuration is private and stays outside this repository. Set `mode` to `local` and supply the existing `peer` connection fields. The systemd collector runs as the existing server user with its existing key access. Its telemetry output is readable by the platform group but not writable by the platform account.

`nginx-operations.conf` mounts the console under the existing Superapp HTTPS hostname. Every asset/API request requires the existing Superapp owner session using an internal auth subrequest. Session cookies are used only by that gate and are stripped before forwarding to the operations process. The child recovery application remains loopback and read only.

Prepare deployment through the registered disk staging helper and check current target files before any install. The actual installation receipt, source-database snapshot and rollback copies belong in the private migration workspace. Do not copy production connection configuration, credentials or incident databases into a public bundle.

Restart policy and enablement do not prove a physical reboot. PC independence is verified by disabling the Windows collector, stopping the Windows platform and observing native server-side captures and recovery afterward.

Collector unit template: create zonkrik-monitor with access only to its report directory and your existing SSH identity; adapt User/Group for your deployment.

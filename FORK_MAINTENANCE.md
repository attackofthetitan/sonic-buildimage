# Updating SONiC on the Delta AG9032v1

Use `~/sonic-buildimage-maint` to update the fork and `~/sonic-buildimage` to build the image. Only `master` is published to the fork, and the mirror updates automatically.

## Update the fork

```bash
cd ~/sonic-buildimage-maint
bash scripts/fork-refresh-ag9032v1.sh --check
```

The script checks whether the patches still apply to the latest version of SONiC. If it skips a patch, make sure the change is already upstream before continuing.

The local build has a different default password set in `rules/config`, which is why the command includes `--allow-default-password`. Leave it out if the password is unchanged.

```bash
bash scripts/fork-refresh-ag9032v1.sh --no-fetch --build-worktree ../sonic-buildimage --allow-default-password
```

Review the changes listed by the script and check that `rules/config` is the only file that differs between the two branches.

```bash
git diff --name-only refresh/ag9032v1..build/ag9032v1
```

## Build the image

Save any local changes to the submodules before running `make init`. There's no need to run `make reset` for a normal update as it deletes local changes and cached files.

```bash
cd ~/sonic-buildimage
make init
bash ../sonic-buildimage-maint/scripts/build-ag9032v1.sh
```

The build produces two images. Install **`target/sonic-broadcom-legacy-th.bin`** on the AG9032v1 as the generic `sonic-broadcom.bin` doesn't support this switch.

## Check the switch

Once the switch has rebooted, allow a few minutes for `pmon` to start before running the following commands on the switch.

```bash
show version
systemctl is-active platform-modules-ag9032v1 pddf-platform-init pmon
docker exec pmon supervisorctl status psud thermalctld xcvrd
show platform psustatus
show platform fan
show platform temperature
show interfaces status
show interfaces breakout current-mode Ethernet88
```

Check that the switch booted the new image, all three services are active and the three processes in `pmon` show `RUNNING`. If `pmon` fails to start, check `docker logs pmon` and `journalctl -u pmon` before restarting it.

Check the fan speeds, temperatures and power supplies. If a power supply isn't installed, its fan should also show as absent. Make sure the links are up at the expected speeds and traffic is passing without errors.

Before testing breakout, back up the switch configuration and select an unused port from each of the four groups, for example `Ethernet88`, `Ethernet16`, `Ethernet32` and `Ethernet64`. Test both `4x25G[10G]` and `2x50G`, checking traffic and error counters on each port. If SONiC reports a dependency, stop and review the port configuration.

Save the configuration and reboot the switch to make sure it retains the selected breakout mode. Once verified, restore `1x100G[40G]` and the original port configuration, then save the changes.

## Publish

```bash
cd ~/sonic-buildimage-maint
bash scripts/fork-refresh-ag9032v1.sh --print-promotion
```

The script prints the commands to review and publish the update. Run `git diff` as shown and review the changes before running the full `git push` command, which updates `master` and tags the previous version. If the push fails, check what changed on GitHub before trying again.

The build branch contains the local password, so never push it or use `git push --all`.

After the push, run `git status` and save any local changes or unpublished commits before updating your local copy of `master`.

```bash
git fetch origin
test "$(git rev-parse refs/private/promotion)" = "$(git rev-parse origin/master)" && git switch -C master origin/master && git branch -d refresh/ag9032v1
```

To find previous versions of the fork, run `git tag --list 'before-*'`. To roll back the switch, boot the previous image.

## If there's a conflict

Run `git status` in `~/sonic-buildimage-maint` to see which files have conflicts. Fix them, stage the changes with `git add` and follow the instructions in `git status` to continue the rebase or cherry-pick. Once it finishes, resume the update.

```bash
git switch master
bash scripts/fork-refresh-ag9032v1.sh --resume --no-fetch
git -C ../sonic-buildimage switch --no-recurse-submodules build/ag9032v1
```

## Setting up a new build machine

Back up the local build settings on the old machine.

```bash
cd ~/sonic-buildimage-maint
(umask 077 && git bundle create ../private-profile.bundle refs/private/ag9032v1-profile)
```

Copy `private-profile.bundle` to your home directory on the new machine and keep it private as it contains the password.

```bash
cd ~
git clone https://github.com/attackofthetitan/sonic-buildimage.git sonic-buildimage-maint
cd sonic-buildimage-maint
git remote add upstream https://github.com/sonic-net/sonic-buildimage.git
git remote set-url --push upstream DISABLED
git worktree add -b build/ag9032v1 ../sonic-buildimage master
git fetch --no-tags ../private-profile.bundle refs/private/ag9032v1-profile:refs/private/ag9032v1-profile
```

export type UpdateStage = "recovery" | "download" | "install";
export type OwnerUpdateResult =
  | "installed"
  | "cancelled"
  | "session-expired"
  | "recovery-denied"
  | "failed";

export interface UpdateCandidate {
  version: string;
  download(): Promise<void>;
  install(): Promise<void>;
}

export interface OwnerUpdateDependencies {
  candidate: UpdateCandidate;
  ownerSessionStatus(): Promise<boolean>;
  confirm(version: string): boolean | Promise<boolean>;
  prepareRecovery(): Promise<boolean>;
  onProgress?(stage: UpdateStage): void;
}

/**
 * Enforce the owner-confirmed update sequence.
 *
 * The verified Core Lite recovery point is prepared before the update bundle
 * is downloaded. Installation is unreachable unless the owner session,
 * explicit confirmation and recovery gate all succeed.
 */
export async function installOwnerConfirmedUpdate(
  dependencies: OwnerUpdateDependencies,
): Promise<OwnerUpdateResult> {
  try {
    if ((await dependencies.ownerSessionStatus()) !== true) {
      return "session-expired";
    }
    if (!(await dependencies.confirm(dependencies.candidate.version))) {
      return "cancelled";
    }

    dependencies.onProgress?.("recovery");
    if ((await dependencies.prepareRecovery()) !== true) {
      return "recovery-denied";
    }

    dependencies.onProgress?.("download");
    await dependencies.candidate.download();

    // Download can take long enough for the owner session to expire or be revoked.
    // Revalidate immediately before invoking the native installer.
    if ((await dependencies.ownerSessionStatus()) !== true) {
      return "session-expired";
    }

    dependencies.onProgress?.("install");
    await dependencies.candidate.install();
    return "installed";
  } catch {
    // Native/network errors may contain paths, URLs or other implementation
    // details. The UI maps this result to a fixed, non-sensitive message.
    return "failed";
  }
}

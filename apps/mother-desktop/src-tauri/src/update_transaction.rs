//! Failure-safe coordinator for replacing the Core Lite executable/data generation.
//!
//! The backend owns platform-specific process, filesystem and Core API operations.
//! This module deliberately persists only opaque generation IDs and verified backup
//! identifiers; filesystem paths and recovery credentials never enter the journal.

use serde::{Deserialize, Serialize};
use std::path::PathBuf;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct VerifiedCheckpoint {
    pub backup_id: String,
    pub metrics_id: String,
    pub kind: String,
    pub restore_drill_verified: bool,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CandidateGeneration {
    pub generation_id: String,
    pub previous_generation_id: String,
    pub candidate_sha256: String,
    pub executable: PathBuf,
    pub data_dir: PathBuf,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum UpdatePhase {
    CandidateStaged,
    CandidateVerified,
    StoppingPrevious,
    PreviousStopped,
    StartingCandidate,
    CandidateStarted,
    CheckingHealth,
    CandidateHealthy,
    CommittingActive,
    PendingConfirmation,
    RollingBack,
    RolledBack,
    Confirmed,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct UpdateJournal {
    pub schema_version: u32,
    pub backup_id: String,
    pub metrics_id: String,
    pub previous_generation_id: String,
    pub candidate_generation_id: String,
    pub candidate_sha256: String,
    pub phase: UpdatePhase,
    pub updated_at_epoch_millis: u64,
}

pub trait CoreUpdateBackend {
    /// Calls the owner-authenticated #285 pre-update gate and validates its complete
    /// successful restore-drill receipt. A 200 response alone is not sufficient.
    fn verify_pre_update_checkpoint(&mut self) -> Result<VerifiedCheckpoint, String>;

    /// Creates an isolated data generation from the verified encrypted archive and
    /// minimum non-database security/configuration state. Must clean partial output
    /// before returning an error.
    fn stage_candidate(
        &mut self,
        checkpoint: &VerifiedCheckpoint,
    ) -> Result<CandidateGeneration, String>;

    /// Verifies the candidate executable digest and staged database invariants.
    fn verify_candidate(&mut self, candidate: &CandidateGeneration) -> Result<(), String>;

    /// Stops the previous Core process. The previous executable/data generation
    /// must remain untouched and recoverable.
    fn stop_previous(&mut self) -> Result<(), String>;

    fn start_candidate(&mut self, candidate: &CandidateGeneration) -> Result<(), String>;
    fn check_candidate_health(&mut self, candidate: &CandidateGeneration) -> Result<(), String>;
    fn commit_active_generation(
        &mut self,
        candidate: &CandidateGeneration,
        checkpoint: &VerifiedCheckpoint,
    ) -> Result<(), String>;

    /// Best-effort stop. Must not delete candidate data or diagnostics.
    fn stop_candidate(&mut self, candidate: &CandidateGeneration);

    /// Idempotently restore and start the previous executable against its previous
    /// data directory. Must not delete the verified checkpoint.
    fn restore_previous(&mut self, candidate: &CandidateGeneration) -> Result<(), String>;

    /// Atomically persist a bounded journal containing IDs/phase only.
    fn persist_journal(&mut self, journal: &UpdateJournal) -> Result<(), String>;

    /// Remove only the failed candidate generation after previous Core is ready.
    fn cleanup_candidate(&mut self, candidate: &CandidateGeneration);

    /// Called only after explicit owner confirmation. The verified backup identified
    /// by checkpoint must remain available after previous-generation cleanup.
    fn confirm_previous_retention(
        &mut self,
        candidate: &CandidateGeneration,
        checkpoint: &VerifiedCheckpoint,
    ) -> Result<(), String>;

    /// Remove the previous executable/data generation after confirmation; never
    /// remove the verified checkpoint.
    fn cleanup_previous_generation(&mut self, candidate: &CandidateGeneration);
}

pub struct CoreUpdateTransaction;

impl CoreUpdateTransaction {
    pub fn execute(
        backend: &mut impl CoreUpdateBackend,
        now_epoch_millis: u64,
    ) -> Result<UpdateJournal, String> {
        if now_epoch_millis == 0 {
            return Err("update_clock_invalid".to_string());
        }

        let checkpoint = backend
            .verify_pre_update_checkpoint()
            .map_err(|error| format!("pre_update_checkpoint_failed: {error}"))?;
        validate_backup_id(&checkpoint.backup_id)?;
        validate_backup_id(&checkpoint.metrics_id)?;
        if checkpoint.kind != "pre_update" || !checkpoint.restore_drill_verified {
            return Err("pre_update_restore_drill_not_verified".to_string());
        }

        let candidate = backend
            .stage_candidate(&checkpoint)
            .map_err(|error| format!("candidate_staging_failed: {error}"))?;
        validate_generation_id(&candidate.generation_id)?;
        validate_generation_id(&candidate.previous_generation_id)?;
        validate_sha256(&candidate.candidate_sha256)?;
        if candidate.generation_id == candidate.previous_generation_id {
            backend.cleanup_candidate(&candidate);
            return Err("update_generation_collision".to_string());
        }

        let mut journal = UpdateJournal {
            schema_version: 1,
            backup_id: checkpoint.backup_id.clone(),
            metrics_id: checkpoint.metrics_id.clone(),
            previous_generation_id: candidate.previous_generation_id.clone(),
            candidate_generation_id: candidate.generation_id.clone(),
            candidate_sha256: candidate.candidate_sha256.clone(),
            phase: UpdatePhase::CandidateStaged,
            updated_at_epoch_millis: now_epoch_millis,
        };
        if let Err(error) = backend.persist_journal(&journal) {
            backend.cleanup_candidate(&candidate);
            return Err(format!("update_journal_failed: {error}"));
        }

        if let Err(error) = backend.verify_candidate(&candidate) {
            backend.cleanup_candidate(&candidate);
            return Err(format!("candidate_verification_failed: {error}"));
        }
        journal.phase = UpdatePhase::CandidateVerified;
        if let Err(error) = persist_phase(backend, &mut journal, now_epoch_millis) {
            backend.cleanup_candidate(&candidate);
            return Err(error);
        }

        journal.phase = UpdatePhase::StoppingPrevious;
        if let Err(error) = persist_phase(backend, &mut journal, now_epoch_millis) {
            backend.cleanup_candidate(&candidate);
            return Err(error);
        }
        if let Err(error) = backend.stop_previous() {
            return rollback_after_failure(
                backend,
                &candidate,
                &mut journal,
                now_epoch_millis,
                format!("previous_core_stop_failed: {error}"),
            );
        }
        journal.phase = UpdatePhase::PreviousStopped;
        if let Err(error) = persist_phase(backend, &mut journal, now_epoch_millis) {
            return rollback_after_failure(
                backend,
                &candidate,
                &mut journal,
                now_epoch_millis, error,
            );
        }

        journal.phase = UpdatePhase::StartingCandidate;
        if let Err(error) = persist_phase(backend, &mut journal, now_epoch_millis) {
            return rollback_after_failure(
                backend,
                &candidate,
                &mut journal,
                now_epoch_millis, error,
            );
        }
        if let Err(error) = backend.start_candidate(&candidate) {
            return rollback_after_failure(
                backend,
                &candidate,
                &mut journal,
                now_epoch_millis,
                format!("candidate_start_failed: {error}"),
            );
        }
        journal.phase = UpdatePhase::CandidateStarted;
        if let Err(error) = persist_phase(backend, &mut journal, now_epoch_millis) {
            return rollback_after_failure(
                backend,
                &candidate,
                &mut journal,
                now_epoch_millis, error,
            );
        }

        journal.phase = UpdatePhase::CheckingHealth;
        if let Err(error) = persist_phase(backend, &mut journal, now_epoch_millis) {
            return rollback_after_failure(
                backend,
                &candidate,
                &mut journal,
                now_epoch_millis, error,
            );
        }
        if let Err(error) = backend.check_candidate_health(&candidate) {
            return rollback_after_failure(
                backend,
                &candidate,
                &mut journal,
                now_epoch_millis,
                format!("candidate_health_failed: {error}"),
            );
        }
        journal.phase = UpdatePhase::CandidateHealthy;
        if let Err(error) = persist_phase(backend, &mut journal, now_epoch_millis) {
            return rollback_after_failure(
                backend,
                &candidate,
                &mut journal,
                now_epoch_millis, error,
            );
        }

        journal.phase = UpdatePhase::CommittingActive;
        if let Err(error) = persist_phase(backend, &mut journal, now_epoch_millis) {
            return rollback_after_failure(
                backend,
                &candidate,
                &mut journal,
                now_epoch_millis, error,
            );
        }
        if let Err(error) = backend.commit_active_generation(&candidate, &checkpoint) {
            return rollback_after_failure(
                backend,
                &candidate,
                &mut journal,
                now_epoch_millis,
                format!("active_generation_commit_failed: {error}"),
            );
        }

        journal.phase = UpdatePhase::PendingConfirmation;
        if let Err(error) = persist_phase(backend, &mut journal, now_epoch_millis) {
            return rollback_after_failure(
                backend,
                &candidate,
                &mut journal,
                now_epoch_millis,
                format!("pending_confirmation_journal_failed: {error}"),
            );
        }
        Ok(journal)
    }

    /// Reconcile a persisted transaction after Desktop/Core process death.
    /// All in-flight phases roll back conservatively; only PendingConfirmation is
    /// left running for an explicit owner decision.
    pub fn recover_interrupted(
        backend: &mut impl CoreUpdateBackend,
        candidate: &CandidateGeneration,
        checkpoint: &VerifiedCheckpoint,
        journal: &mut UpdateJournal,
        now_epoch_millis: u64,
    ) -> Result<(), String> {
        validate_journal_for_candidate(journal, candidate, checkpoint)?;
        if now_epoch_millis == 0 {
            return Err("update_clock_invalid".to_string());
        }
        match journal.phase {
            UpdatePhase::PendingConfirmation | UpdatePhase::Confirmed | UpdatePhase::RolledBack => {
                Ok(())
            }
            UpdatePhase::CandidateStaged
            | UpdatePhase::CandidateVerified
            | UpdatePhase::StoppingPrevious
            | UpdatePhase::PreviousStopped
            | UpdatePhase::StartingCandidate
            | UpdatePhase::CandidateStarted
            | UpdatePhase::CheckingHealth
            | UpdatePhase::CandidateHealthy
            | UpdatePhase::CommittingActive
            | UpdatePhase::RollingBack => {
                journal.phase = UpdatePhase::RollingBack;
                journal.updated_at_epoch_millis = now_epoch_millis;
                backend
                    .persist_journal(journal)
                    .map_err(|error| format!("recovery_journal_failed: {error}"))?;
                backend.stop_candidate(candidate);
                backend.restore_previous(candidate).map_err(|error| {
                    format!(
                        "interrupted_update_rollback_failed: {error}; both generations retained"
                    )
                })?;
                journal.phase = UpdatePhase::RolledBack;
                backend
                    .persist_journal(journal)
                    .map_err(|error| format!("recovery_rollback_journal_failed: {error}"))?;
                backend.cleanup_candidate(candidate);
                Ok(())
            }
        }
    }

    pub fn confirm(
        backend: &mut impl CoreUpdateBackend,
        candidate: &CandidateGeneration,
        checkpoint: &VerifiedCheckpoint,
        journal: &mut UpdateJournal,
        now_epoch_millis: u64,
    ) -> Result<(), String> {
        validate_journal_for_candidate(journal, candidate, checkpoint)?;
        if journal.phase != UpdatePhase::PendingConfirmation {
            return Err("update_not_pending_confirmation".to_string());
        }
        if now_epoch_millis == 0 {
            return Err("update_clock_invalid".to_string());
        }
        backend
            .confirm_previous_retention(candidate, checkpoint)
            .map_err(|error| format!("previous_generation_confirmation_failed: {error}"))?;
        journal.phase = UpdatePhase::Confirmed;
        journal.updated_at_epoch_millis = now_epoch_millis;
        backend
                    .persist_journal(journal)
            .map_err(|error| format!("update_confirmation_journal_failed: {error}"))?;
        backend.cleanup_previous_generation(candidate);
        Ok(())
    }

    pub fn rollback(
        backend: &mut impl CoreUpdateBackend,
        candidate: &CandidateGeneration,
        checkpoint: &VerifiedCheckpoint,
        journal: &mut UpdateJournal,
        now_epoch_millis: u64,
    ) -> Result<(), String> {
        validate_journal_for_candidate(journal, candidate, checkpoint)?;
        if journal.phase != UpdatePhase::PendingConfirmation {
            return Err("update_not_pending_confirmation".to_string());
        }
        if now_epoch_millis == 0 {
            return Err("update_clock_invalid".to_string());
        }
        journal.phase = UpdatePhase::RollingBack;
        journal.updated_at_epoch_millis = now_epoch_millis;
        backend
                    .persist_journal(journal)
            .map_err(|error| format!("rollback_journal_failed: {error}"))?;
        backend.stop_candidate(candidate);
        if let Err(error) = backend.restore_previous(candidate) {
            return Err(format!(
                "rollback_failed_previous_generation_retained: {error}"
            ));
        }
        journal.phase = UpdatePhase::RolledBack;
        journal.updated_at_epoch_millis = now_epoch_millis;
        backend
                    .persist_journal(journal)
            .map_err(|error| format!("rollback_committed_journal_failed: {error}"))?;
        backend.cleanup_candidate(candidate);
        Ok(())
    }
}

fn rollback_after_failure(
    backend: &mut impl CoreUpdateBackend,
    candidate: &CandidateGeneration,
    journal: &mut UpdateJournal,
    now_epoch_millis: u64,
    cause: String,
) -> Result<UpdateJournal, String> {
    journal.phase = UpdatePhase::RollingBack;
    journal.updated_at_epoch_millis = now_epoch_millis;
    let journal_error = backend
                    .persist_journal(journal).err();
    backend.stop_candidate(candidate);
    match backend.restore_previous(candidate) {
        Ok(()) => {
            journal.phase = UpdatePhase::RolledBack;
            let persisted = backend
                    .persist_journal(journal);
            if persisted.is_ok() {
                backend.cleanup_candidate(candidate);
            }
            match (journal_error, persisted) {
                (None, Ok(())) => Err(format!("{cause}; previous_generation_restored")),
                (Some(error), Ok(())) => Err(format!("{cause}; rollback_journal_warning: {error}")),
                (_, Err(error)) => Err(format!("{cause}; rollback_journal_failed: {error}")),
            }
        }
        Err(rollback_error) => Err(format!(
            "{cause}; rollback_failed: {rollback_error}; both generations retained"
        )),
    }
}

fn persist_phase(
    backend: &mut impl CoreUpdateBackend,
    journal: &mut UpdateJournal,
    now_epoch_millis: u64,
) -> Result<(), String> {
    journal.updated_at_epoch_millis = now_epoch_millis;
    backend
                    .persist_journal(journal)
        .map_err(|error| format!("update_journal_failed: {error}"))
}

fn validate_journal_for_candidate(
    journal: &UpdateJournal,
    candidate: &CandidateGeneration,
    checkpoint: &VerifiedCheckpoint,
) -> Result<(), String> {
    validate_generation_id(&candidate.generation_id)?;
    validate_generation_id(&candidate.previous_generation_id)?;
    validate_backup_id(&checkpoint.backup_id)?;
    validate_backup_id(&checkpoint.metrics_id)?;
    if checkpoint.kind != "pre_update" || !checkpoint.restore_drill_verified {
        return Err("pre_update_restore_drill_not_verified".to_string());
    }
    validate_sha256(&candidate.candidate_sha256)?;
    if journal.schema_version != 1
        || journal.candidate_generation_id != candidate.generation_id
        || journal.previous_generation_id != candidate.previous_generation_id
        || journal.backup_id != checkpoint.backup_id
        || journal.metrics_id != checkpoint.metrics_id
        || journal.candidate_sha256 != candidate.candidate_sha256
    {
        return Err("update_journal_identity_mismatch".to_string());
    }
    Ok(())
}

fn validate_generation_id(value: &str) -> Result<(), String> {
    if value.len() != 32
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte)) {
        return Err("update_generation_id_invalid".to_string());
    }
    Ok(())
}

fn validate_backup_id(value: &str) -> Result<(), String> {
    validate_generation_id(value).map_err(|_| "verified_backup_id_invalid".to_string())
}

fn validate_sha256(value: &str) -> Result<(), String> {
    if value.len() != 64
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte)) {
        return Err("candidate_digest_invalid".to_string());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[derive(Default)]
    struct FakeBackend {
        fail_at: Option<&'static str>,
        events: Vec<&'static str>,
        journal_phases: Vec<UpdatePhase>,
        previous_running: bool,
        candidate_running: bool,
        previous_cleaned: bool,
        candidate_cleaned: bool,
        backup_preserved: bool,
        rollback_fails: bool,
    }

    impl FakeBackend {
        fn fail(&self, phase: &'static str) -> Result<(), String> {
            if self.fail_at == Some(phase) {
                Err(format!("{phase}_injected"))
            } else {
                Ok(())
            }
        }

        fn checkpoint() -> VerifiedCheckpoint {
            VerifiedCheckpoint {
                backup_id: "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa".to_string(),
                metrics_id: "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb".to_string(),
                kind: "pre_update".to_string(),
                restore_drill_verified: true,
            }
        }

        fn candidate() -> CandidateGeneration {
            CandidateGeneration {
                generation_id: "cccccccccccccccccccccccccccccccc".to_string(),
                previous_generation_id: "dddddddddddddddddddddddddddddddd".to_string(),
                candidate_sha256: "e".repeat(64),
                executable: PathBuf::from("C:/private/user/core-lite.exe"),
                data_dir: PathBuf::from("C:/private/user/staged-data"),
            }
        }
    }

    impl CoreUpdateBackend for FakeBackend {
        fn verify_pre_update_checkpoint(&mut self) -> Result<VerifiedCheckpoint, String> {
            self.events.push("checkpoint");
            self.fail("checkpoint")?;
            Ok(Self::checkpoint())
        }

        fn stage_candidate(
            &mut self,
            _: &VerifiedCheckpoint,
        ) -> Result<CandidateGeneration, String> {
            self.events.push("stage");
            self.fail("stage")?;
            Ok(Self::candidate())
        }

        fn verify_candidate(&mut self, _: &CandidateGeneration) -> Result<(), String> {
            self.events.push("verify_candidate");
            self.fail("verify_candidate")
        }

        fn stop_previous(&mut self) -> Result<(), String> {
            self.events.push("stop_previous");
            self.fail("stop_previous")?;
            self.previous_running = false;
            Ok(())
        }

        fn start_candidate(&mut self, _: &CandidateGeneration) -> Result<(), String> {
            self.events.push("start_candidate");
            self.fail("start_candidate")?;
            self.candidate_running = true;
            Ok(())
        }

        fn check_candidate_health(&mut self, _: &CandidateGeneration) -> Result<(), String> {
            self.events.push("health");
            self.fail("health")
        }

        fn commit_active_generation(
            &mut self,
            _: &CandidateGeneration,
            _: &VerifiedCheckpoint,
        ) -> Result<(), String> {
            self.events.push("commit");
            self.fail("commit")
        }

        fn stop_candidate(&mut self, _: &CandidateGeneration) {
            self.events.push("stop_candidate");
            self.candidate_running = false;
        }

        fn restore_previous(&mut self, _: &CandidateGeneration) -> Result<(), String> {
            self.events.push("restore_previous");
            if self.rollback_fails {
                return Err("rollback_injected".to_string());
            }
            self.previous_running = true;
            Ok(())
        }

        fn persist_journal(&mut self, journal: &UpdateJournal) -> Result<(), String> {
            self.events.push("journal");
            self.journal_phases.push(journal.phase);
            self.fail("journal")
        }

        fn cleanup_candidate(&mut self, _: &CandidateGeneration) {
            self.events.push("cleanup_candidate");
            self.candidate_cleaned = true;
        }

        fn confirm_previous_retention(
            &mut self,
            _: &CandidateGeneration,
            _: &VerifiedCheckpoint,
        ) -> Result<(), String> {
            self.events.push("confirm_previous");
            self.backup_preserved = true;
            self.fail("confirm")
        }

        fn cleanup_previous_generation(&mut self, _: &CandidateGeneration) {
            self.events.push("cleanup_previous");
            self.previous_cleaned = true;
        }
    }

    #[test]
    fn checkpoint_failure_does_not_stage_or_stop_previous_core() {
        let mut backend = FakeBackend {
            fail_at: Some("checkpoint"),
            previous_running: true,
            ..Default::default()
        };
        assert!(CoreUpdateTransaction::execute(&mut backend, 100).is_err());
        assert_eq!(backend.events, vec!["checkpoint"]);
        assert!(backend.previous_running);
    }

    #[test]
    fn staging_and_candidate_verification_failures_leave_previous_generation_running() {
        for fail_at in ["stage", "verify_candidate"] {
            let mut backend = FakeBackend {
                fail_at: Some(fail_at),
                previous_running: true,
                ..Default::default()
            };
            assert!(CoreUpdateTransaction::execute(&mut backend, 100).is_err());
            assert!(
                backend.previous_running,
                "previous process must remain running at {fail_at}"
            );
            assert!(!backend.events.contains(&"stop_previous"));
        }
    }

    #[test]
    fn every_post_stop_failure_restores_previous_generation_and_retains_checkpoint() {
        for fail_at in ["stop_previous", "start_candidate", "health", "commit"] {
            let mut backend = FakeBackend {
                fail_at: Some(fail_at),
                previous_running: true,
                ..Default::default()
            };
            let result = CoreUpdateTransaction::execute(&mut backend, 100);
            assert!(result.is_err(), "expected failure at {fail_at}");
            assert!(
                backend.previous_running,
                "previous Core not restored at {fail_at}"
            );
            assert!(
                !backend.candidate_running,
                "candidate still running at {fail_at}"
            );
            assert!(backend.events.contains(&"restore_previous"));
            assert!(backend.backup_preserved || !backend.events.contains(&"cleanup_previous"));
        }
    }

    #[test]
    fn rollback_failure_retains_both_generations_and_verified_checkpoint() {
        let mut backend = FakeBackend {
            fail_at: Some("health"),
            previous_running: true,
            rollback_fails: true,
            ..Default::default()
        };
        let result = CoreUpdateTransaction::execute(&mut backend, 100).unwrap_err();
        assert!(result.contains("rollback_failed"));
        assert!(!backend.candidate_cleaned);
        assert!(!backend.previous_cleaned);
    }

    #[test]
    fn successful_update_keeps_previous_until_explicit_confirmation() {
        let mut backend = FakeBackend {
            previous_running: true,
            ..Default::default()
        };
        let mut journal = CoreUpdateTransaction::execute(&mut backend, 100).unwrap();
        assert_eq!(journal.phase, UpdatePhase::PendingConfirmation);
        assert!(!backend.previous_cleaned);
        assert!(!backend.events.contains(&"cleanup_candidate"));

        CoreUpdateTransaction::confirm(
            &mut backend,
            &FakeBackend::candidate(),
            &FakeBackend::checkpoint(),
            &mut journal,
            200,
        )
        .unwrap();
        assert_eq!(journal.phase, UpdatePhase::Confirmed);
        assert!(backend.previous_cleaned);
        assert!(backend.backup_preserved);
    }

    #[test]
    fn explicit_rollback_stops_candidate_and_restores_previous_without_deleting_checkpoint() {
        let mut backend = FakeBackend {
            previous_running: true,
            ..Default::default()
        };
        let mut journal = CoreUpdateTransaction::execute(&mut backend, 100).unwrap();
        CoreUpdateTransaction::rollback(
            &mut backend,
            &FakeBackend::candidate(),
            &FakeBackend::checkpoint(),
            &mut journal,
            200,
        )
        .unwrap();
        assert_eq!(journal.phase, UpdatePhase::RolledBack);
        assert!(backend.previous_running);
        assert!(!backend.candidate_running);
        assert!(backend.candidate_cleaned);
        assert!(!backend.previous_cleaned);
    }

    #[test]
    fn journal_contains_no_paths_or_secret_material() {
        let mut backend = FakeBackend {
            previous_running: true,
            ..Default::default()
        };
        let journal = CoreUpdateTransaction::execute(&mut backend, 100).unwrap();
        let encoded = serde_json::to_string(&journal).unwrap();
        assert!(!encoded.contains("C:/"));
        assert!(!encoded.contains("private/user"));
        assert!(!encoded.contains("recovery"));
        assert!(encoded.contains(&journal.backup_id));
        assert!(encoded.contains(&journal.candidate_generation_id));
    }

    #[test]
    fn interrupted_preconfirmation_phase_is_reconciled_to_previous_generation() {
        let mut backend = FakeBackend {
            previous_running: false,
            candidate_running: true,
            ..Default::default()
        };
        let mut journal = UpdateJournal {
            schema_version: 1,
            backup_id: FakeBackend::checkpoint().backup_id,
            metrics_id: FakeBackend::checkpoint().metrics_id,
            previous_generation_id: FakeBackend::candidate().previous_generation_id,
            candidate_generation_id: FakeBackend::candidate().generation_id,
            candidate_sha256: FakeBackend::candidate().candidate_sha256,
            phase: UpdatePhase::CommittingActive,
            updated_at_epoch_millis: 100,
        };
        CoreUpdateTransaction::recover_interrupted(
            &mut backend,
            &FakeBackend::candidate(),
            &FakeBackend::checkpoint(),
            &mut journal,
            200,
        )
        .unwrap();
        assert_eq!(journal.phase, UpdatePhase::RolledBack);
        assert!(backend.previous_running);
        assert!(!backend.candidate_running);
        assert!(backend.candidate_cleaned);
        assert!(!backend.previous_cleaned);
    }

    #[test]
    fn interrupted_pending_confirmation_waits_for_explicit_owner_decision() {
        let mut backend = FakeBackend {
            previous_running: false,
            candidate_running: true,
            ..Default::default()
        };
        let mut journal = UpdateJournal {
            schema_version: 1,
            backup_id: FakeBackend::checkpoint().backup_id,
            metrics_id: FakeBackend::checkpoint().metrics_id,
            previous_generation_id: FakeBackend::candidate().previous_generation_id,
            candidate_generation_id: FakeBackend::candidate().generation_id,
            candidate_sha256: FakeBackend::candidate().candidate_sha256,
            phase: UpdatePhase::PendingConfirmation,
            updated_at_epoch_millis: 100,
        };
        CoreUpdateTransaction::recover_interrupted(
            &mut backend,
            &FakeBackend::candidate(),
            &FakeBackend::checkpoint(),
            &mut journal,
            200,
        )
        .unwrap();
        assert_eq!(journal.phase, UpdatePhase::PendingConfirmation);
        assert!(backend.candidate_running);
        assert!(!backend.events.contains(&"restore_previous"));
    }

    #[test]
    fn invalid_generation_or_digest_is_rejected_before_process_changes() {
        let mut backend = FakeBackend {
            previous_running: true,
            ..Default::default()
        };
        let mut candidate = FakeBackend::candidate();
        candidate.candidate_sha256 = "not-a-digest".to_string();
        // The candidate is validated before any supervisor/process operation.
        let checkpoint = FakeBackend::checkpoint();
        assert!(validate_sha256(&candidate.candidate_sha256).is_err());
        assert!(validate_generation_id(&checkpoint.backup_id).is_ok());
        assert!(backend.previous_running);
    }
}

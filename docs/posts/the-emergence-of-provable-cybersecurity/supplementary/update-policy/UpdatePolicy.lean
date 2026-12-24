-- Appendix A candidate. Not compiled or kernel-checked in this environment.
import Mathlib

structure UpdateRequest where
  signatureValid : Bool
  signerAuthorized : Bool
  targetCompatible : Bool
  version : Nat

structure DeviceState where
  installedVersion : Nat

def UpdatePolicy (u : UpdateRequest) (s : DeviceState) : Prop :=
  u.signatureValid = true ∧
  u.signerAuthorized = true ∧
  u.targetCompatible = true ∧
  s.installedVersion < u.version

def acceptUpdate (u : UpdateRequest) (s : DeviceState) : Bool :=
  u.signatureValid && u.signerAuthorized && u.targetCompatible &&
  decide (s.installedVersion < u.version)

theorem acceptUpdate_correct (u : UpdateRequest) (s : DeviceState) :
    acceptUpdate u s = true ↔ UpdatePolicy u s := by
  simp [acceptUpdate, UpdatePolicy, Bool.and_eq_true] <;> tauto

theorem accepted_update_is_newer (u : UpdateRequest) (s : DeviceState)
    (h : acceptUpdate u s = true) : s.installedVersion < u.version := by
  exact ((acceptUpdate_correct u s).mp h).2.2.2

theorem accepted_update_has_valid_signature (u : UpdateRequest) (s : DeviceState)
    (h : acceptUpdate u s = true) : u.signatureValid = true := by
  exact ((acceptUpdate_correct u s).mp h).1

theorem accepted_update_has_authorized_signer (u : UpdateRequest) (s : DeviceState)
    (h : acceptUpdate u s = true) : u.signerAuthorized = true := by
  exact ((acceptUpdate_correct u s).mp h).2.1

def currentDevice : DeviceState := { installedVersion := 10 }
def legitimateUpdate : UpdateRequest := ⟨true, true, true, 11⟩
def rollbackUpdate : UpdateRequest := ⟨true, true, true, 9⟩
def unauthorizedUpdate : UpdateRequest := ⟨true, false, true, 12⟩

#eval acceptUpdate legitimateUpdate currentDevice
#eval acceptUpdate rollbackUpdate currentDevice
#eval acceptUpdate unauthorizedUpdate currentDevice

def acceptUpdateMutant (u : UpdateRequest) (s : DeviceState) : Bool :=
  u.signatureValid && u.targetCompatible && decide (s.installedVersion < u.version)

#eval acceptUpdateMutant unauthorizedUpdate currentDevice

theorem mutant_violates_policy :
    ∃ (u : UpdateRequest) (s : DeviceState),
      acceptUpdateMutant u s = true ∧ ¬ UpdatePolicy u s := by
  refine ⟨unauthorizedUpdate, currentDevice, ?_⟩
  decide

#print axioms acceptUpdate_correct
#print axioms accepted_update_is_newer
#print axioms accepted_update_has_valid_signature
#print axioms accepted_update_has_authorized_signer
#print axioms mutant_violates_policy

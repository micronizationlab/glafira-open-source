package com.glafira.mobile.sync

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class OutboxBudgetTest {
    @Test
    fun defaultLimitIsOneMiB() {
        val budget = OutboxBudget()

        assertEquals(1_048_576L, budget.limitBytes)
        assertEquals(1_048_576L, budget.remainingBytes(0L))
    }

    @Test
    fun customPositiveLimitIsSupported() {
        val budget = OutboxBudget(limitBytes = 256L)

        assertTrue(budget.canAdmit(currentUsageBytes = 200L, operationBytes = 56L))
        assertEquals(56L, budget.remainingBytes(200L))
    }

    @Test
    fun exactBoundaryIsAdmitted() {
        val budget = OutboxBudget(limitBytes = 100L)

        assertTrue(budget.canAdmit(currentUsageBytes = 60L, operationBytes = 40L))
        assertEquals(0L, budget.remainingBytes(100L))
    }

    @Test
    fun operationOverRemainingCapacityIsRejected() {
        val budget = OutboxBudget(limitBytes = 100L)

        assertFalse(budget.canAdmit(currentUsageBytes = 60L, operationBytes = 41L))
    }

    @Test
    fun fullOrOverLimitQueueHasNoRemainingCapacity() {
        val budget = OutboxBudget(limitBytes = 100L)

        assertFalse(budget.canAdmit(currentUsageBytes = 100L, operationBytes = 1L))
        assertFalse(budget.canAdmit(currentUsageBytes = 150L, operationBytes = 1L))
        assertEquals(0L, budget.remainingBytes(100L))
        assertEquals(0L, budget.remainingBytes(150L))
    }

    @Test
    fun largeValuesDoNotOverflowAdmissionArithmetic() {
        val budget = OutboxBudget(limitBytes = Long.MAX_VALUE)

        assertFalse(
            budget.canAdmit(
                currentUsageBytes = Long.MAX_VALUE - 1L,
                operationBytes = Long.MAX_VALUE,
            ),
        )
        assertEquals(1L, budget.remainingBytes(Long.MAX_VALUE - 1L))
        assertEquals(0L, budget.remainingBytes(Long.MAX_VALUE))
    }

    @Test(expected = IllegalArgumentException::class)
    fun zeroLimitIsRejected() {
        OutboxBudget(limitBytes = 0L)
    }

    @Test(expected = IllegalArgumentException::class)
    fun negativeLimitIsRejected() {
        OutboxBudget(limitBytes = -1L)
    }

    @Test(expected = IllegalArgumentException::class)
    fun negativeCurrentUsageIsRejectedForAdmission() {
        OutboxBudget().canAdmit(currentUsageBytes = -1L, operationBytes = 1L)
    }

    @Test(expected = IllegalArgumentException::class)
    fun negativeCurrentUsageIsRejectedForRemainingCapacity() {
        OutboxBudget().remainingBytes(-1L)
    }

    @Test(expected = IllegalArgumentException::class)
    fun zeroOperationSizeIsRejected() {
        OutboxBudget().canAdmit(currentUsageBytes = 0L, operationBytes = 0L)
    }

    @Test(expected = IllegalArgumentException::class)
    fun negativeOperationSizeIsRejected() {
        OutboxBudget().canAdmit(currentUsageBytes = 0L, operationBytes = -1L)
    }
}

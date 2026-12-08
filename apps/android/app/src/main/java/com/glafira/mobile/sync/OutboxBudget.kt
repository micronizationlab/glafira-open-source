package com.glafira.mobile.sync

/**
 * Enforces the aggregate byte budget for pending Android outbox operations.
 *
 * This class is a pure admission policy: callers provide the current serialized
 * byte usage and the serialized size of the candidate operation.
 */
class OutboxBudget(
    val limitBytes: Long = DEFAULT_LIMIT_BYTES,
) {
    init {
        require(limitBytes > 0L) { "limitBytes must be positive" }
    }

    /**
     * Returns whether an operation can be added without exceeding the limit.
     *
     * The subtraction is performed only after proving current usage is below
     * the limit, avoiding addition overflow for large operation sizes.
     */
    fun canAdmit(currentUsageBytes: Long, operationBytes: Long): Boolean {
        require(currentUsageBytes >= 0L) { "currentUsageBytes must not be negative" }
        require(operationBytes > 0L) { "operationBytes must be positive" }

        if (currentUsageBytes >= limitBytes) return false
        return operationBytes <= limitBytes - currentUsageBytes
    }

    /**
     * Returns non-negative remaining capacity for the current pending outbox.
     */
    fun remainingBytes(currentUsageBytes: Long): Long {
        require(currentUsageBytes >= 0L) { "currentUsageBytes must not be negative" }
        if (currentUsageBytes >= limitBytes) return 0L
        return limitBytes - currentUsageBytes
    }

    companion object {
        const val DEFAULT_LIMIT_BYTES: Long = 1_048_576L
    }
}

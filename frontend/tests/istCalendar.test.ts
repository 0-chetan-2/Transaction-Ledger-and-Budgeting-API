import assert from "node:assert/strict";
import { test } from "node:test";

import {
    getCurrentIstCalendarMonth,
    getIstDayDateRange,
    getIstMonthDateRange,
} from "../src/utils/istCalendar.ts";

test("selected financial month is independent of the browser timezone", () => {
    const previousTimeZone = process.env.TZ;
    const instant = new Date("2025-12-31T19:00:00.000Z");

    try {
        process.env.TZ = "UTC";
        const utcResult = getCurrentIstCalendarMonth(instant);

        process.env.TZ = "America/Los_Angeles";
        const pacificResult = getCurrentIstCalendarMonth(instant);

        assert.deepEqual(utcResult, { month: 1, year: 2026 });
        assert.deepEqual(pacificResult, utcResult);
    } finally {
        if (previousTimeZone === undefined) {
            delete process.env.TZ;
        } else {
            process.env.TZ = previousTimeZone;
        }
    }
});

test("IST month range uses explicit offset and PostgreSQL microsecond precision", () => {
    assert.deepEqual(getIstMonthDateRange(2026, 1), {
        startDate: "2026-01-01T00:00:00+05:30",
        endDate: "2026-01-31T23:59:59.999999+05:30",
    });

    assert.deepEqual(getIstMonthDateRange(2024, 2), {
        startDate: "2024-02-01T00:00:00+05:30",
        endDate: "2024-02-29T23:59:59.999999+05:30",
    });
});

test("IST day range includes the final PostgreSQL microsecond independent of process timezone", () => {
    const previousTimeZone = process.env.TZ;

    try {
        process.env.TZ = "UTC";
        const utcResult = getIstDayDateRange("2026-04-10");

        process.env.TZ = "America/Los_Angeles";
        const pacificResult = getIstDayDateRange("2026-04-10");

        process.env.TZ = "Asia/Kolkata";
        const istResult = getIstDayDateRange("2026-04-10");

        assert.deepEqual(utcResult, {
            startDate: "2026-04-10T00:00:00+05:30",
            endDate: "2026-04-10T23:59:59.999999+05:30",
        });
        assert.deepEqual(pacificResult, utcResult);
        assert.deepEqual(istResult, utcResult);
    } finally {
        if (previousTimeZone === undefined) {
            delete process.env.TZ;
        } else {
            process.env.TZ = previousTimeZone;
        }
    }
});

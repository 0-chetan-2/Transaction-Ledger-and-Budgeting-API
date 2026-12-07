const IST_TIME_ZONE = "Asia/Kolkata";

export interface CalendarMonth {
    month: number;
    year: number;
}

export interface IstMonthDateRange {
    startDate: string;
    endDate: string;
}

export interface IstDayDateRange {
    startDate: string;
    endDate: string;
}

export function getCurrentIstCalendarMonth(instant: Date = new Date()): CalendarMonth {
    const parts = new Intl.DateTimeFormat("en-US", {
        timeZone: IST_TIME_ZONE,
        month: "numeric",
        year: "numeric",
    }).formatToParts(instant);

    return {
        month: Number(parts.find((part) => part.type === "month")?.value),
        year: Number(parts.find((part) => part.type === "year")?.value),
    };
}

export function getIstMonthDateRange(year: number, month: number): IstMonthDateRange {
    const monthText = String(month).padStart(2, "0");
    const lastDay = new Date(Date.UTC(year, month, 0)).getUTCDate();
    const lastDayText = String(lastDay).padStart(2, "0");

    return {
        startDate: `${year}-${monthText}-01T00:00:00+05:30`,
        endDate: `${year}-${monthText}-${lastDayText}T23:59:59.999999+05:30`,
    };
}

export function getIstDayDateRange(date: string): IstDayDateRange {
    return {
        startDate: `${date}T00:00:00+05:30`,
        endDate: `${date}T23:59:59.999999+05:30`,
    };
}

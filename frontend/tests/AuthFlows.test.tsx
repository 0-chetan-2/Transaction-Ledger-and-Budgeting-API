import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";

import Login from "../src/pages/Login";
import Register from "../src/pages/Register";
import ProtectedRoute from "../src/components/ProtectedRoute";
import { AuthProvider, useAuth } from "../src/context/AuthContext";
import { getCurrentUser, loginUser, registerUser } from "../src/api/auth";
import type { UserResponse } from "../src/types/auth";

vi.mock("../src/api/auth", () => ({
    getCurrentUser: vi.fn(),
    loginUser: vi.fn(),
    registerUser: vi.fn(),
}));

const mockGetCurrentUser = vi.mocked(getCurrentUser);
const mockLoginUser = vi.mocked(loginUser);
const mockRegisterUser = vi.mocked(registerUser);

const user: UserResponse = {
    id: "user-1",
    username: "cheta",
    email: "cheta@example.com",
    created_at: "2025-01-01T00:00:00Z",
};

const credentials = { email: user.email, password: "secure-password" };
const token = { access_token: "test-access-token", token_type: "bearer" };

function axiosDetailError(detail: unknown) {
    return Object.assign(new Error("Request failed"), {
        isAxiosError: true,
        response: { data: { detail } },
    });
}

function LocationText() {
    return <output aria-label="Current route">{useLocation().pathname}</output>;
}

function AuthRoutes({ initialPath }: { initialPath: string }) {
    return (
        <MemoryRouter initialEntries={[initialPath]}>
            <AuthProvider>
                <LocationText />
                <Routes>
                    <Route path="/login" element={<Login />} />
                    <Route path="/register" element={<Register />} />
                    <Route element={<ProtectedRoute />}>
                        <Route path="/private" element={<h1>Private workspace</h1>} />
                        <Route path="/" element={<h1>Authenticated workspace</h1>} />
                    </Route>
                </Routes>
            </AuthProvider>
        </MemoryRouter>
    );
}

function AuthStateHarness() {
    const { user: currentUser, isAuthenticated, isLoading, login, logout } = useAuth();
    return (
        <div>
            <p aria-live="polite">
                {isLoading
                    ? "Checking session"
                    : isAuthenticated
                        ? `Authenticated as ${currentUser?.username}`
                        : "Unauthenticated"}
            </p>
            <button onClick={() => void login(credentials).catch(() => {})}>Test login</button>
            <button onClick={logout}>Test logout</button>
        </div>
    );
}

function renderAuthHarness() {
    return render(
        <AuthProvider>
            <AuthStateHarness />
        </AuthProvider>,
    );
}

describe("authentication workflows", () => {
    beforeEach(() => {
        localStorage.clear();
        mockGetCurrentUser.mockResolvedValue(user);
        mockLoginUser.mockResolvedValue(token);
        mockRegisterUser.mockResolvedValue(user);
    });

    afterEach(() => {
        cleanup();
        localStorage.clear();
    });

    it("starts unauthenticated when no session token is stored", async () => {
        renderAuthHarness();

        expect(await screen.findByText("Unauthenticated")).toBeInTheDocument();
        expect(mockGetCurrentUser).not.toHaveBeenCalled();
    });

    it("restores a valid session from the stored access token", async () => {
        localStorage.setItem("access_token", token.access_token);
        renderAuthHarness();

        expect(await screen.findByText("Authenticated as cheta")).toBeInTheDocument();
        expect(mockGetCurrentUser).toHaveBeenCalledTimes(1);
        expect(localStorage.getItem("access_token")).toBe(token.access_token);
    });

    it("clears an expired session token and remains unauthenticated", async () => {
        localStorage.setItem("access_token", "expired-token");
        mockGetCurrentUser.mockRejectedValue(new Error("Unauthorized"));
        renderAuthHarness();

        expect(await screen.findByText("Unauthenticated")).toBeInTheDocument();
        expect(localStorage.getItem("access_token")).toBeNull();
    });

    it("stores the login token and updates the authenticated context state", async () => {
        mockGetCurrentUser.mockImplementation(async () => {
            expect(localStorage.getItem("access_token")).toBe(token.access_token);
            return user;
        });
        renderAuthHarness();

        fireEvent.click(screen.getByRole("button", { name: "Test login" }));

        expect(await screen.findByText("Authenticated as cheta")).toBeInTheDocument();
        expect(mockLoginUser).toHaveBeenCalledWith(credentials);
        expect(localStorage.getItem("access_token")).toBe(token.access_token);
    });

    it("removes a newly received token when current-user loading fails", async () => {
        mockGetCurrentUser.mockRejectedValue(new Error("Profile request failed"));
        renderAuthHarness();

        fireEvent.click(screen.getByRole("button", { name: "Test login" }));

        expect(await screen.findByText("Unauthenticated")).toBeInTheDocument();
        expect(localStorage.getItem("access_token")).toBeNull();
    });

    it("logout clears the stored token and authenticated user", async () => {
        localStorage.setItem("access_token", token.access_token);
        renderAuthHarness();
        expect(await screen.findByText("Authenticated as cheta")).toBeInTheDocument();

        fireEvent.click(screen.getByRole("button", { name: "Test logout" }));

        expect(screen.getByText("Unauthenticated")).toBeInTheDocument();
        expect(localStorage.getItem("access_token")).toBeNull();
    });

    it("redirects unauthenticated users from a protected route to login", async () => {
        render(<AuthRoutes initialPath="/private" />);

        expect(await screen.findByRole("heading", { name: "Welcome back" })).toBeInTheDocument();
        expect(screen.getByLabelText("Current route")).toHaveTextContent("/login");
        expect(screen.queryByRole("heading", { name: "Private workspace" })).not.toBeInTheDocument();
    });

    it("allows an authenticated user to access a protected route", async () => {
        localStorage.setItem("access_token", token.access_token);
        render(<AuthRoutes initialPath="/private" />);

        expect(await screen.findByRole("heading", { name: "Private workspace" })).toBeInTheDocument();
    });

    it("does not redirect while the stored session is still being checked", async () => {
        localStorage.setItem("access_token", token.access_token);
        let finishRestore!: (value: UserResponse) => void;
        mockGetCurrentUser.mockReturnValue(new Promise((resolve) => {
            finishRestore = resolve;
        }));
        render(<AuthRoutes initialPath="/private" />);

        expect(screen.getByText("Checking your session...")).toBeInTheDocument();
        expect(screen.getByLabelText("Current route")).toHaveTextContent("/private");
        expect(screen.queryByRole("heading", { name: "Welcome back" })).not.toBeInTheDocument();

        await act(async () => finishRestore(user));
        expect(await screen.findByRole("heading", { name: "Private workspace" })).toBeInTheDocument();
    });

    it("requires login fields and validates the email format", () => {
        render(<AuthRoutes initialPath="/login" />);
        const email = screen.getByLabelText("Email address") as HTMLInputElement;
        const password = screen.getByLabelText("Password") as HTMLInputElement;

        expect(email).toBeRequired();
        expect(password).toBeRequired();
        expect(email.validity.valueMissing).toBe(true);
        fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
        expect(mockLoginUser).not.toHaveBeenCalled();
        fireEvent.change(email, { target: { value: "not-an-email" } });
        expect(email.validity.typeMismatch).toBe(true);
        fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
        expect(mockLoginUser).not.toHaveBeenCalled();
    });

    it("logs in, stores the session token and navigates after the user profile loads", async () => {
        render(<AuthRoutes initialPath="/login" />);
        fireEvent.change(screen.getByLabelText("Email address"), { target: { value: user.email } });
        fireEvent.change(screen.getByLabelText("Password"), { target: { value: credentials.password } });
        fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

        expect(await screen.findByRole("heading", { name: "Authenticated workspace" })).toBeInTheDocument();
        expect(mockLoginUser).toHaveBeenCalledWith(credentials);
        expect(localStorage.getItem("access_token")).toBe(token.access_token);
        expect(screen.getByLabelText("Current route")).toHaveTextContent("/");
    });

    it("shows credential errors without navigating or retaining a token", async () => {
        mockLoginUser.mockRejectedValue(axiosDetailError("Invalid email or password"));
        render(<AuthRoutes initialPath="/login" />);
        fireEvent.change(screen.getByLabelText("Email address"), { target: { value: user.email } });
        fireEvent.change(screen.getByLabelText("Password"), { target: { value: "wrong-password" } });
        fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

        expect(await screen.findByText("Invalid email or password")).toBeInTheDocument();
        expect(screen.getByLabelText("Current route")).toHaveTextContent("/login");
        expect(localStorage.getItem("access_token")).toBeNull();
    });

    it("shows a network error message on login failure", async () => {
        mockLoginUser.mockRejectedValue(new Error("Network unavailable"));
        render(<AuthRoutes initialPath="/login" />);
        fireEvent.change(screen.getByLabelText("Email address"), { target: { value: user.email } });
        fireEvent.change(screen.getByLabelText("Password"), { target: { value: credentials.password } });
        fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

        expect(await screen.findByText("Something went wrong. Please try again.")).toBeInTheDocument();
    });

    it("renders Pydantic login validation errors as safe field messages", async () => {
        mockLoginUser.mockRejectedValue(axiosDetailError([
            {
                type: "string_too_short",
                loc: ["body", "password"],
                msg: "String should have at least 8 characters",
                input: "private-password-input",
                ctx: { min_length: 8, secret: "private-context-value" },
            },
        ]));
        render(<AuthRoutes initialPath="/login" />);
        fireEvent.change(screen.getByLabelText("Email address"), { target: { value: user.email } });
        fireEvent.change(screen.getByLabelText("Password"), { target: { value: credentials.password } });
        fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

        expect(await screen.findByText("Password: String should have at least 8 characters")).toBeInTheDocument();
        expect(document.body).not.toHaveTextContent("private-password-input");
        expect(document.body).not.toHaveTextContent("private-context-value");
        expect(document.body).not.toHaveTextContent("body.password");
    });

    it("renders Pydantic registration validation errors without exposing submitted values", async () => {
        mockRegisterUser.mockRejectedValue(axiosDetailError([
            {
                type: "value_error",
                loc: ["body", "email"],
                msg: "value is not a valid email address",
                input: "private-email-input@example.com",
                ctx: { reason: "private-context-value" },
            },
        ]));
        render(<AuthRoutes initialPath="/register" />);
        fireEvent.change(screen.getByLabelText("Username"), { target: { value: user.username } });
        fireEvent.change(screen.getByLabelText("Email address"), { target: { value: user.email } });
        fireEvent.change(screen.getByLabelText("Password"), { target: { value: credentials.password } });
        fireEvent.click(screen.getByRole("button", { name: "Create account" }));

        expect(await screen.findByText("Email address: value is not a valid email address")).toBeInTheDocument();
        expect(document.body).not.toHaveTextContent("private-email-input@example.com");
        expect(document.body).not.toHaveTextContent("private-context-value");
    });

    it("uses the login fallback for an unknown API error shape", async () => {
        mockLoginUser.mockRejectedValue(axiosDetailError({ message: "private server diagnostic" }));
        render(<AuthRoutes initialPath="/login" />);
        fireEvent.change(screen.getByLabelText("Email address"), { target: { value: user.email } });
        fireEvent.change(screen.getByLabelText("Password"), { target: { value: credentials.password } });
        fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

        expect(await screen.findByText("Unable to sign in. Check your credentials.")).toBeInTheDocument();
        expect(document.body).not.toHaveTextContent("private server diagnostic");
    });

    it("uses the registration fallback for an unknown API error shape", async () => {
        mockRegisterUser.mockRejectedValue(axiosDetailError({ message: "private server diagnostic" }));
        render(<AuthRoutes initialPath="/register" />);
        fireEvent.change(screen.getByLabelText("Username"), { target: { value: user.username } });
        fireEvent.change(screen.getByLabelText("Email address"), { target: { value: user.email } });
        fireEvent.change(screen.getByLabelText("Password"), { target: { value: credentials.password } });
        fireEvent.click(screen.getByRole("button", { name: "Create account" }));

        expect(await screen.findByText("Unable to create your account.")).toBeInTheDocument();
        expect(document.body).not.toHaveTextContent("private server diagnostic");
    });

    it("redacts credential-like values from string API errors", async () => {
        mockLoginUser.mockRejectedValue(axiosDetailError(
            "Invalid credentials: password=hunter2 token=private-jwt",
        ));
        render(<AuthRoutes initialPath="/login" />);
        fireEvent.change(screen.getByLabelText("Email address"), { target: { value: user.email } });
        fireEvent.change(screen.getByLabelText("Password"), { target: { value: credentials.password } });
        fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

        expect(await screen.findByText(
            "Invalid credentials: password=[redacted] token=[redacted]",
        )).toBeInTheDocument();
        expect(document.body).not.toHaveTextContent("hunter2");
        expect(document.body).not.toHaveTextContent("private-jwt");
    });

    it("does not display server stack traces from API errors", async () => {
        mockLoginUser.mockRejectedValue(axiosDetailError(
            'Traceback (most recent call last): File "server.py", line 42, in login',
        ));
        render(<AuthRoutes initialPath="/login" />);
        fireEvent.change(screen.getByLabelText("Email address"), { target: { value: user.email } });
        fireEvent.change(screen.getByLabelText("Password"), { target: { value: credentials.password } });
        fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

        expect(await screen.findByText("Unable to sign in. Check your credentials.")).toBeInTheDocument();
        expect(document.body).not.toHaveTextContent("server.py");
    });

    it("disables login submission and shows progress while the API request is pending", async () => {
        let finishLogin!: (value: typeof token) => void;
        mockLoginUser.mockReturnValue(new Promise((resolve) => {
            finishLogin = resolve;
        }));
        render(<AuthRoutes initialPath="/login" />);
        fireEvent.change(screen.getByLabelText("Email address"), { target: { value: user.email } });
        fireEvent.change(screen.getByLabelText("Password"), { target: { value: credentials.password } });
        fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

        expect(screen.getByRole("button", { name: "Signing in..." })).toBeDisabled();
        await act(async () => finishLogin(token));
        expect(await screen.findByRole("heading", { name: "Authenticated workspace" })).toBeInTheDocument();
    });

    it("validates registration required fields, email and minimum password length", () => {
        render(<AuthRoutes initialPath="/register" />);
        const username = screen.getByLabelText("Username") as HTMLInputElement;
        const email = screen.getByLabelText("Email address") as HTMLInputElement;
        const password = screen.getByLabelText("Password") as HTMLInputElement;

        expect(username).toBeRequired();
        expect(email).toBeRequired();
        expect(password).toBeRequired();
        expect(username.validity.valueMissing).toBe(true);
        expect(email.validity.valueMissing).toBe(true);
        expect(password.validity.valueMissing).toBe(true);
        fireEvent.click(screen.getByRole("button", { name: "Create account" }));
        expect(mockRegisterUser).not.toHaveBeenCalled();
        fireEvent.change(username, { target: { value: "ab" } });
        fireEvent.change(email, { target: { value: "invalid-email" } });
        fireEvent.change(password, { target: { value: "short" } });
        expect(username).toHaveAttribute("minLength", "3");
        expect(email.validity.typeMismatch).toBe(true);
        expect(password).toHaveAttribute("minLength", "8");
        fireEvent.click(screen.getByRole("button", { name: "Create account" }));
        expect(mockRegisterUser).not.toHaveBeenCalled();
    });

    it("registers, logs in, stores the token and navigates into the workspace", async () => {
        render(<AuthRoutes initialPath="/register" />);
        fireEvent.change(screen.getByLabelText("Username"), { target: { value: user.username } });
        fireEvent.change(screen.getByLabelText("Email address"), { target: { value: user.email } });
        fireEvent.change(screen.getByLabelText("Password"), { target: { value: credentials.password } });
        fireEvent.click(screen.getByRole("button", { name: "Create account" }));

        expect(await screen.findByRole("heading", { name: "Authenticated workspace" })).toBeInTheDocument();
        expect(mockRegisterUser).toHaveBeenCalledWith({
            username: user.username,
            email: user.email,
            password: credentials.password,
        });
        expect(mockLoginUser).toHaveBeenCalledWith(credentials);
        expect(localStorage.getItem("access_token")).toBe(token.access_token);
    });

    it("shows duplicate-email API conflicts without navigating", async () => {
        mockRegisterUser.mockRejectedValue(axiosDetailError("Email already registered"));
        render(<AuthRoutes initialPath="/register" />);
        fireEvent.change(screen.getByLabelText("Username"), { target: { value: user.username } });
        fireEvent.change(screen.getByLabelText("Email address"), { target: { value: user.email } });
        fireEvent.change(screen.getByLabelText("Password"), { target: { value: credentials.password } });
        fireEvent.click(screen.getByRole("button", { name: "Create account" }));

        expect(await screen.findByText("Email already registered")).toBeInTheDocument();
        expect(screen.getByLabelText("Current route")).toHaveTextContent("/register");
        expect(mockLoginUser).not.toHaveBeenCalled();
    });

    it("shows a network error when registration fails", async () => {
        mockRegisterUser.mockRejectedValue(new Error("Network unavailable"));
        render(<AuthRoutes initialPath="/register" />);
        fireEvent.change(screen.getByLabelText("Username"), { target: { value: user.username } });
        fireEvent.change(screen.getByLabelText("Email address"), { target: { value: user.email } });
        fireEvent.change(screen.getByLabelText("Password"), { target: { value: credentials.password } });
        fireEvent.click(screen.getByRole("button", { name: "Create account" }));

        expect(await screen.findByText("Something went wrong. Please try again.")).toBeInTheDocument();
    });

    it("disables registration submission and shows progress while registration is pending", async () => {
        let finishRegistration!: (value: UserResponse) => void;
        mockRegisterUser.mockReturnValue(new Promise((resolve) => {
            finishRegistration = resolve;
        }));
        render(<AuthRoutes initialPath="/register" />);
        fireEvent.change(screen.getByLabelText("Username"), { target: { value: user.username } });
        fireEvent.change(screen.getByLabelText("Email address"), { target: { value: user.email } });
        fireEvent.change(screen.getByLabelText("Password"), { target: { value: credentials.password } });
        fireEvent.click(screen.getByRole("button", { name: "Create account" }));

        expect(screen.getByRole("button", { name: "Creating account..." })).toBeDisabled();
        await act(async () => finishRegistration(user));
        expect(await screen.findByRole("heading", { name: "Authenticated workspace" })).toBeInTheDocument();
    });
});

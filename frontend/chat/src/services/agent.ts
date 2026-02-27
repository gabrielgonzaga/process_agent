
export interface AgentResponse {
    text?: string;
    toolCalls?: ToolCall[];
    toolOutputs?: any[];
}

export interface ToolCall {
    name: string;
    args: any;
}


// Basic UUID generator pathing if uuid is not available, or use crypto.randomUUID
function generateUUID() {
    if (typeof crypto !== 'undefined' && crypto.randomUUID) {
        return crypto.randomUUID();
    }
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function (c) {
        var r = Math.random() * 16 | 0, v = c == 'x' ? r : (r & 0x3 | 0x8);
        return v.toString(16);
    });
}

function getSessionId(): string {
    const STORAGE_KEY = 'process_agent_session_id';
    let sessionId = localStorage.getItem(STORAGE_KEY);
    if (!sessionId) {
        sessionId = generateUUID();
        localStorage.setItem(STORAGE_KEY, sessionId);
    }
    return sessionId;
}

async function ensureSession(appName: string, userId: string, sessionId: string) {
    // Attempt to create session. If it exists, this might fail or return existing.
    // We can try to GET it first, or just POST to create/ensure.
    // The previous curl test showed POST /apps/.../sessions/ID works and returns the session.
    try {
        const checkRes = await fetch(`/api/apps/${appName}/users/${userId}/sessions/${sessionId}`, {
            method: 'GET'
        });
        if (checkRes.ok) return; // Session exists
    } catch (e) {
        // Ignore and try create
    }

    try {
        await fetch(`/api/apps/${appName}/users/${userId}/sessions/${sessionId}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({})
        });
    } catch (e) {
        console.warn("Failed to ensure session:", e);
    }
}

export async function sendMessage(query: string): Promise<AgentResponse> {
    const appName = "app"; // Hardcoded for now based on backend testing
    const userId = "test-user"; // Hardcoded or get from auth
    const sessionId = getSessionId();

    // Ensure session exists before running
    // Optimization: we could only do this once per page load or session init
    await ensureSession(appName, userId, sessionId);

    const payload = {
        app_name: appName,
        user_id: userId,
        session_id: sessionId,
        new_message: {
            role: "user",
            parts: [{ text: query }]
        }
    };

    const response = await fetch('/api/run', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify(payload),
    });

    if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`Agent request failed: ${response.status} ${response.statusText} - ${errorText}`);
    }

    const events = await response.json();

    // Parse events to find model response
    // Response is Array<Event>
    // Event structure: { content: { role: "model", parts: [{text: "..."}] }, ... }

    let text = "";
    const toolCalls: ToolCall[] = [];
    const toolOutputs: any[] = [];

    if (Array.isArray(events)) {
        for (const event of events) {
            if (event.content) {
                if (event.content.role === 'model' && event.content.parts) {
                    for (const part of event.content.parts) {
                        if (part.text) {
                            text += part.text;
                        }
                        if (part.functionCall) {
                            toolCalls.push({
                                name: part.functionCall.name,
                                args: part.functionCall.args
                            });
                        }
                    }
                }

                // Handle Tool Outputs (FunctionResponse)
                // Check in all parts regardless of role, or specifically user/tool roles
                if (event.content.parts) {
                    for (const part of event.content.parts) {
                        if (part.functionResponse) {
                            toolOutputs.push(part.functionResponse);
                        }
                    }
                }
            }
        }
    }

    return {
        text: text,
        toolCalls: toolCalls,
        toolOutputs: toolOutputs
    };
}

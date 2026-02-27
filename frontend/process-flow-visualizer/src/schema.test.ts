import { describe, it, expect } from 'vitest';
import { ProcessNode, Process, ProcessVersion } from './types';

describe('Schema Compliance', () => {
    it('should accept SERVICE_TASK as a valid ProcessNode type', () => {
        const node: ProcessNode = {
            id: 1,
            swimlane_id: 101,
            type: 'SERVICE_TASK',
            label: 'Automated Check',
            metadata: { retry_policy: '3x' },
            created_at: new Date().toISOString()
        };
        expect(node.type).toBe('SERVICE_TASK');
    });

    it('should support category in Process', () => {
        const process: Process = {
            id: 1,
            name: 'Test Process',
            process_key: 'TEST_KEY',
            owner_id: 'user@example.com',
            current_status_code: 'ACTIVE',
            description: 'Test Description',
            category: 'Finance',
            created_at: new Date().toISOString()
        };
        expect(process.category).toBe('Finance');
    });
});

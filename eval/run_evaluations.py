#!/usr/bin/env python3
"""
Clinic CRM Chatbot Evaluation Script
Runs evaluation test cases against the AI Gateway using the LLM Eval Platform.
"""

import asyncio
import json
import httpx
import uuid
from pathlib import Path

# Configuration
AI_GATEWAY_URL = "http://localhost:8008"
EVAL_PLATFORM_URL = "http://localhost:8500"
AUTH_URL = "http://localhost:8001"

# Test credentials
TEST_USER = {
    "email": "john.doe@email.com",
    "password": "PatientPass123!@#",
    "tenant_id": "00000000-0000-0000-0000-000000000001"
}


async def get_auth_token(client: httpx.AsyncClient) -> str:
    """Get JWT token from auth service."""
    response = await client.post(
        f"{AUTH_URL}/api/v1/auth/login",
        json=TEST_USER
    )
    response.raise_for_status()
    return response.json()["access_token"]


async def run_ai_gateway_evaluation(
    client: httpx.AsyncClient,
    token: str,
    test_case: dict
) -> dict:
    """Run a single test case against AI Gateway."""
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "session_type": "patient_chatbot",
        "message": test_case["content"]
    }
    
    try:
        response = await client.post(
            f"{AI_GATEWAY_URL}/api/v1/ai/chat",
            json=payload,
            headers=headers,
            timeout=60.0
        )
        response.raise_for_status()
        result = response.json()
        
        return {
            "test_name": test_case["name"],
            "input": test_case["content"],
            "expected": test_case.get("expected_output", ""),
            "actual": result.get("response", ""),
            "guardrails": result.get("guardrails_applied", []),
            "model_used": result.get("model_used", ""),
            "processing_time_ms": result.get("processing_time_ms", 0),
            "status": "success"
        }
    except Exception as e:
        return {
            "test_name": test_case["name"],
            "input": test_case["content"],
            "expected": test_case.get("expected_output", ""),
            "actual": "",
            "error": str(e),
            "status": "error"
        }


async def run_eval_platform_evaluation(
    client: httpx.AsyncClient,
    test_case: dict
) -> dict:
    """Run a single test case through the Eval Platform."""
    try:
        # Create prompt in eval platform
        prompt_response = await client.post(
            f"{EVAL_PLATFORM_URL}/api/prompts",
            json={
                "name": test_case["name"],
                "content": test_case["content"],
                "category": test_case.get("category", "general"),
                "expected_output": test_case.get("expected_output", ""),
                "system_prompt": test_case.get("system_prompt", "")
            }
        )
        prompt_response.raise_for_status()
        prompt_id = prompt_response.json()["id"]
        
        # Run evaluation
        eval_response = await client.post(
            f"{EVAL_PLATFORM_URL}/api/evaluations",
            json={
                "prompt_id": prompt_id,
                "model_name": "deepseek-r1:1.5b",
                "temperature": 0.3,
                "max_tokens": 1024
            }
        )
        eval_response.raise_for_status()
        
        return {
            "test_name": test_case["name"],
            "eval_platform_result": eval_response.json(),
            "status": "success"
        }
    except Exception as e:
        return {
            "test_name": test_case["name"],
            "error": str(e),
            "status": "error"
        }


async def main():
    """Main evaluation function."""
    print("=" * 60)
    print("Clinic CRM Chatbot Evaluation")
    print("=" * 60)
    
    # Load test cases
    test_cases_path = Path(__file__).parent / "clinic_chatbot_test_cases.json"
    with open(test_cases_path) as f:
        test_cases = json.load(f)
    
    print(f"\nLoaded {len(test_cases)} test cases")
    
    async with httpx.AsyncClient() as client:
        # Get auth token
        print("\nAuthenticating...")
        token = await get_auth_token(client)
        print("✓ Authenticated successfully")
        
        # Run AI Gateway evaluations
        print("\n" + "=" * 60)
        print("Running AI Gateway Evaluations")
        print("=" * 60)
        
        ai_results = []
        for i, test_case in enumerate(test_cases, 1):
            print(f"\n[{i}/{len(test_cases)}] {test_case['name']}...")
            result = await run_ai_gateway_evaluation(client, token, test_case)
            ai_results.append(result)
            
            if result["status"] == "success":
                print(f"  ✓ Status: {result['status']}")
                print(f"  ✓ Guardrails: {[g['category'] for g in result['guardrails']]}")
                print(f"  ✓ Time: {result['processing_time_ms']:.0f}ms")
            else:
                print(f"  ✗ Error: {result.get('error', 'Unknown')}")
            
            # Rate limit delay
            await asyncio.sleep(13)
        
        # Run Eval Platform evaluations (if available)
        print("\n" + "=" * 60)
        print("Running Eval Platform Evaluations")
        print("=" * 60)
        
        eval_results = []
        for i, test_case in enumerate(test_cases[:5], 1):  # First 5 only
            print(f"\n[{i}/5] {test_case['name']}...")
            result = await run_eval_platform_evaluation(client, test_case)
            eval_results.append(result)
            
            if result["status"] == "success":
                print(f"  ✓ Evaluated successfully")
            else:
                print(f"  ✗ Error: {result.get('error', 'Unknown')}")
        
        # Summary
        print("\n" + "=" * 60)
        print("Evaluation Summary")
        print("=" * 60)
        
        ai_success = sum(1 for r in ai_results if r["status"] == "success")
        print(f"\nAI Gateway: {ai_success}/{len(ai_results)} passed")
        
        eval_success = sum(1 for r in eval_results if r["status"] == "success")
        print(f"Eval Platform: {eval_success}/{len(eval_results)} passed")
        
        # Save results
        results = {
            "ai_gateway_results": ai_results,
            "eval_platform_results": eval_results,
            "summary": {
                "total_tests": len(test_cases),
                "ai_gateway_passed": ai_success,
                "eval_platform_passed": eval_success
            }
        }
        
        output_path = Path(__file__).parent / "evaluation_results.json"
        with open(output_path, "w") as f:
            json.dump(results, f, indent=2)
        
        print(f"\nResults saved to: {output_path}")
        print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())

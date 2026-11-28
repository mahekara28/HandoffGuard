"""Two ADK agents separated by the HandoffGuard release endpoint."""
import argparse
import asyncio
import os
import uuid
from agent_api import BASE, intake_packet, review_packet, wait_for_release

DEFAULT_MODEL = "gemini-3.8-flash"
SOURCE = "Keep the deprecated API alias. Existing clients still call it."
CORRECTION = "Keep the deprecated API alias for existing clients."


async def agent_reply(name, instruction, prompt):
    from google.adk.agents import Agent
    from google.adk.runners import InMemoryRunner
    from google.genai import types
    agent = Agent(name=name, model=os.getenv("GEMINI_MODEL", DEFAULT_MODEL), instruction=instruction)
    runner = InMemoryRunner(agent=agent, app_name="handoffguard")
    session = await runner.session_service.create_session(app_name="handoffguard", user_id="demo")
    message = types.Content(role="user", parts=[types.Part(text=prompt)])
    async for event in runner.run_async(user_id="demo", session_id=session.id, new_message=message):
        if event.is_final_response() and event.content:
            reply = "".join(p.text for p in event.content.parts if p.text and not p.thought)
            if reply.strip():
                return reply
    raise RuntimeError(f"{name} returned no handoff text.")


async def run(change=False, corrects=None):
    if os.getenv("GEMINI_API_KEY") and not os.getenv("GOOGLE_API_KEY"):
        os.environ["GOOGLE_API_KEY"] = os.environ["GEMINI_API_KEY"]

    if corrects:
        prior = await asyncio.to_thread(review_packet, corrects)
        reference, transcript = prior["reference"], prior["source"]
        handoff = "Remove the deprecated API alias." if change else CORRECTION
    else:
        note = await agent_reply(
            "researcher",
            "Write a one-sentence handoff preserving the user's API compatibility requirement.",
            SOURCE,
        )
        # Deliberately simulate a modified message in the contradiction demo.
        handoff = "Remove the deprecated API alias." if change else note
        reference = "ADK alias review " + uuid.uuid4().hex[:8]
        transcript = "Original task: " + SOURCE + "\nResearch agent: " + note

    r = await asyncio.to_thread(intake_packet, reference, transcript, handoff, corrects)
    print(f"Packet: {r['id']}")
    print(f"Desk:   {BASE}")
    if change:
        expectation = "cited conflict - recommended action Reject"
        if corrects:
            expectation += " - related approval includes " + corrects
        print("Reviewer should see: " + expectation, flush=True)
        print("Reject this packet, then submit its corrected revision with:")
        print(f"  python adk_demo.py --corrects {r['id']}")
        return

    print("Reviewer should see: aligned wording - approval required", flush=True)
    print("The implementer is waiting for this current revision to be approved.", flush=True)
    instruction = await asyncio.to_thread(wait_for_release, r["id"])
    plan = await agent_reply("implementer", "Write a brief implementation plan for the approved instruction.", instruction)
    print("Released to implementer:")
    print(plan)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run two ADK agents across the HandoffGuard release gate")
    parser.add_argument("--change", action="store_true",
                        help="Submit the deliberate contradiction; combine with --corrects to revise an approved packet")
    parser.add_argument("--corrects", metavar="PACKET_ID",
                        help="Submit a child revision of this packet (corrected wording unless --change is also set)")
    args = parser.parse_args()
    asyncio.run(run(change=args.change, corrects=args.corrects))

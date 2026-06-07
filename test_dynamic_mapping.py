import httpx
import asyncio
import sys

async def test_validation():
    url_base = "http://localhost:8000/process"
    
    files_to_test = [
        # Using a KPME PDF to test dynamic mapping
        ("kpme-application", "KPME-samples/KPME.pdf")
    ]

    async with httpx.AsyncClient() as client:
        for endpoint, filepath in files_to_test:
            with open(filepath, "rb") as f:
                files = {"files": (filepath.split('/')[-1], f, "application/pdf")}
                response = await client.post(f"{url_base}/{endpoint}", files=files)
                if response.status_code == 200:
                    result = response.json()["results"][0]
                    print(f"Endpoint: {endpoint:18} | File: {filepath.split('/')[-1]:10} | Status: {result['status']:7} | MSG: {result['message']}")
                else:
                    print(f"Failed with status code: {response.status_code}")
                    print(response.text)

if __name__ == "__main__":
    asyncio.run(test_validation())

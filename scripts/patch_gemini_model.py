#!/usr/bin/env python3
"""Patch Gemini model defaults and resilient API error handling."""
import sys
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit("Usage: patch_gemini_model.py <extracted-source-dir>")

source = Path(sys.argv[1]) / "app/src/main/java/com/srcreationfarm/youtubeseopro/MainActivity.java"
if not source.is_file():
    raise SystemExit(f"Android entry point not found: {source}")
text = source.read_text(encoding="utf-8")

original_init = 'prefs=getSharedPreferences("seo",0);showHome();'
migrated_init = 'prefs=getSharedPreferences("seo",0);String savedModel=prefs.getString("gm","");if(savedModel.isEmpty()||savedModel.equals("gemini-2.5-flash"))prefs.edit().putString("gm","gemini-3.8-flash").apply();showHome();'
new_init = 'prefs=getSharedPreferences("seo",0);String savedModel=prefs.getString("gm","");if(savedModel.isEmpty()||savedModel.equals("gemini-2.5-flash")||savedModel.equals("gemini-3.8-flash"))prefs.edit().putString("gm","gemini-3.5-flash").apply();showHome();'
if original_init in text:
    text = text.replace(original_init, new_init, 1)
elif migrated_init in text:
    text = text.replace(migrated_init, new_init, 1)
elif new_init not in text:
    raise SystemExit("Expected Gemini startup code was not found")

text = text.replace('prefs.getString("gm","gemini-3.8-flash")', 'prefs.getString("gm","gemini-3.5-flash")')
text = text.replace('prefs.getString("gm","gemini-2.5-flash")', 'prefs.getString("gm","gemini-3.5-flash")')

start = text.find(' String message(Exception e)')
end = text.find(' String encode(Bitmap b)', start)
if start < 0 or end < 0:
    raise SystemExit("Could not locate message()/encode() methods")
message_method = """ String message(Exception e){String m=e.getMessage()==null?"":e.getMessage();if(m.contains("HTTP 503")||m.contains("HTTP 502")||m.contains("HTTP 500")||m.contains("HTTP 504"))return "AI সার্ভার সাময়িকভাবে ব্যস্ত (503/5xx)। এটি API Key-এর ভুল নয়। কিছুক্ষণ পর আবার চেষ্টা করুন; বিকল্প AI চালু রাখতে Turbo Settings-এ Backup/Groq API Key যোগ করুন।";if(m.contains("HTTP 429"))return "API ব্যবহারের সীমা বা কোটা শেষ হয়েছে (429)। কিছুক্ষণ অপেক্ষা করুন অথবা অন্য API Key/Provider ব্যবহার করুন।";if(m.contains("HTTP 401")||m.contains("HTTP 403"))return "API Key ভুল, নিষ্ক্রিয় অথবা এই API ব্যবহারের অনুমতি নেই। Settings-এ Key যাচাই করুন।";if(m.contains("HTTP 404"))return "নির্বাচিত Gemini Model পাওয়া যায়নি বা generateContent সমর্থন করে না। Model ID gemini-3.5-flash রাখুন।";if(m.contains("HTTP 400"))return "AI Request গ্রহণ করা হয়নি (400)। ছবি/ইনপুট পরিবর্তন করে আবার চেষ্টা করুন।";if(e instanceof java.net.SocketTimeoutException)return "AI সার্ভার থেকে সময়মতো উত্তর আসেনি। ইন্টারনেট পরীক্ষা করে আবার চেষ্টা করুন।";if(m.contains("Invalid Gemini model"))return "Gemini Model ID সঠিক নয়। gemini-3.5-flash ব্যবহার করুন।";return "AI থেকে উত্তর পাওয়া যায়নি। ইন্টারনেট, API Key ও Backup Provider পরীক্ষা করে আবার চেষ্টা করুন।";}\n"""
text = text[:start] + message_method + text[end:]

start = text.find(' String request(String[] p,String prompt,ArrayList<String> pics)')
end = text.find(' String validate(String raw,int t)', start)
if start < 0 or end < 0:
    raise SystemExit("Could not locate request()/validate() methods")
request_method = """ String request(String[] p,String prompt,ArrayList<String> pics)throws Exception{boolean gem=p[0].equals("gemini");JSONObject payload=new JSONObject();String url;if(gem){String model=prefs.getString("gm","gemini-3.5-flash");if(!model.matches("[A-Za-z0-9._-]+"))throw new IOException("Invalid Gemini model ID");url="https://generativelanguage.googleapis.com/v1beta/models/"+model+":generateContent";JSONArray parts=new JSONArray().put(new JSONObject().put("text",prompt));for(String pic:pics)parts.put(new JSONObject().put("inline_data",new JSONObject().put("mime_type","image/jpeg").put("data",pic)));payload.put("contents",new JSONArray().put(new JSONObject().put("parts",parts)));payload.put("generationConfig",new JSONObject().put("responseMimeType","application/json"));}else{url="https://api.groq.com/openai/v1/chat/completions";JSONArray parts=new JSONArray().put(new JSONObject().put("type","text").put("text",prompt));for(String pic:pics)parts.put(new JSONObject().put("type","image_url").put("image_url",new JSONObject().put("url","data:image/jpeg;base64,"+pic)));payload.put("model",prefs.getString("gr","meta-llama/llama-4-scout-17b-16e-instruct")).put("messages",new JSONArray().put(new JSONObject().put("role","user").put("content",parts)));}for(int attempt=0;attempt<3;attempt++){HttpURLConnection con=null;try{con=(HttpURLConnection)new URL(url).openConnection();con.setConnectTimeout(15000);con.setReadTimeout(55000);con.setRequestMethod("POST");con.setDoOutput(true);con.setRequestProperty("Content-Type","application/json");con.setRequestProperty("Accept","application/json");if(gem)con.setRequestProperty("x-goog-api-key",p[1]);else con.setRequestProperty("Authorization","Bearer "+p[1]);try(OutputStream out=con.getOutputStream()){out.write(payload.toString().getBytes("UTF-8"));}int code=con.getResponseCode();InputStream stream=(code>=200&&code<300)?con.getInputStream():con.getErrorStream();ByteArrayOutputStream buffer=new ByteArrayOutputStream();if(stream!=null){try(InputStream in=stream){byte[] chunk=new byte[8192];int n;while((n=in.read(chunk))!=-1)buffer.write(chunk,0,n);}}String body=buffer.toString("UTF-8");if(code<200||code>=300){boolean retry=(code==429||code==500||code==502||code==503||code==504);if(retry&&attempt<2){Thread.sleep(1200L*(attempt+1));continue;}String detail=body.length()>300?body.substring(0,300):body;throw new IOException("HTTP "+code+" "+detail);}JSONObject response=new JSONObject(body);if(gem)return response.getJSONArray("candidates").getJSONObject(0).getJSONObject("content").getJSONArray("parts").getJSONObject(0).getString("text");return response.getJSONArray("choices").getJSONObject(0).getJSONObject("message").getString("content");}catch(java.net.SocketTimeoutException e){if(attempt==2)throw e;Thread.sleep(1200L*(attempt+1));}catch(IOException e){String m=e.getMessage()==null?"":e.getMessage();if(m.startsWith("HTTP ")||attempt==2)throw e;Thread.sleep(1200L*(attempt+1));}finally{if(con!=null)con.disconnect();}}throw new IOException("AI service temporarily unavailable");}\n"""
text = text[:start] + request_method + text[end:]

source.write_text(text, encoding="utf-8")
print("Applied stable Gemini 3.5 Flash default, transient 429/5xx retry, and Bengali actionable error messages.")

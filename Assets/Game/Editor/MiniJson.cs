using System.Collections.Generic;
using System.Globalization;
using System.Text;

namespace Elderglen.EditorTools
{
    /// <summary>A lenient JSON reader (allows // and /* */ comments and trailing commas) into Dictionary/List/double/string/bool.</summary>
    public static class MiniJson
    {
        public static object Parse(string s) { int i = 0; return Value(s, ref i); }

        static void Skip(string s, ref int i)
        {
            while (i < s.Length)
            {
                char c = s[i];
                if (char.IsWhiteSpace(c) || c == ',') { i++; continue; }
                if (c == '/' && i + 1 < s.Length && s[i + 1] == '/') { while (i < s.Length && s[i] != '\n') i++; continue; }
                if (c == '/' && i + 1 < s.Length && s[i + 1] == '*') { i += 2; while (i + 1 < s.Length && !(s[i] == '*' && s[i + 1] == '/')) i++; i += 2; continue; }
                break;
            }
        }

        static object Value(string s, ref int i)
        {
            Skip(s, ref i);
            if (i >= s.Length) return null;
            char c = s[i];
            if (c == '{')
            {
                var d = new Dictionary<string, object>();
                i++;
                while (true)
                {
                    Skip(s, ref i);
                    if (i >= s.Length) return d;
                    if (s[i] == '}') { i++; return d; }
                    string k = Str(s, ref i);
                    Skip(s, ref i);
                    if (i < s.Length && s[i] == ':') i++;
                    d[k] = Value(s, ref i);
                }
            }
            if (c == '[')
            {
                var l = new List<object>();
                i++;
                while (true)
                {
                    Skip(s, ref i);
                    if (i >= s.Length) return l;
                    if (s[i] == ']') { i++; return l; }
                    l.Add(Value(s, ref i));
                }
            }
            if (c == '"') return Str(s, ref i);
            if (s.Substring(i).StartsWith("true")) { i += 4; return true; }
            if (s.Substring(i).StartsWith("false")) { i += 5; return false; }
            if (s.Substring(i).StartsWith("null")) { i += 4; return null; }
            int st = i;
            while (i < s.Length && "+-0123456789.eE".IndexOf(s[i]) >= 0) i++;
            double.TryParse(s.Substring(st, i - st), NumberStyles.Float, CultureInfo.InvariantCulture, out double v);
            if (i == st) i++;
            return v;
        }

        static string Str(string s, ref int i)
        {
            var sb = new StringBuilder();
            if (s[i] != '"') { while (i < s.Length && s[i] != ':' && !char.IsWhiteSpace(s[i])) sb.Append(s[i++]); return sb.ToString(); }
            i++;
            while (i < s.Length && s[i] != '"')
            {
                if (s[i] == '\\' && i + 1 < s.Length)
                {
                    i++;
                    char e = s[i];
                    if (e == 'n') sb.Append('\n'); else if (e == 't') sb.Append('\t');
                    else if (e == 'u' && i + 4 < s.Length) { sb.Append((char)int.Parse(s.Substring(i + 1, 4), NumberStyles.HexNumber)); i += 4; }
                    else sb.Append(e);
                }
                else sb.Append(s[i]);
                i++;
            }
            i++;
            return sb.ToString();
        }
    }
}

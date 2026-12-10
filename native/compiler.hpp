// Native compiler for the local Arandu language, emitting bytecode v1.
#pragma once
#include <regex>
#include <set>
#include <sstream>
#include <cctype>
namespace arandu_compiler {
struct Token { std::string text, kind; };
inline std::vector<Token> lex(const std::string& s) {
    if(s.empty()||s.size()>1000) fail("expressao vazia ou longa");
    static const std::regex pattern(R"re(^(\s+|[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?|"(?:[^"\\\n]|\\.)*"|[A-Za-z][A-Za-z0-9_]*|==|!=|<=|>=|//|[+*/%<>() ,\-]))re");
    std::vector<Token> out;
    size_t i=0;
    while(i<s.size()){
        std::smatch m; std::string tail=s.substr(i);
        if(!std::regex_search(tail,m,pattern)) fail("simbolo invalido na coluna "+std::to_string(i+1));
        std::string t=m.str(); i+=t.size(); unsigned char c=t[0];
        if(std::isspace(c)) continue;
        out.push_back({t,std::isdigit(c)?"number":c=='"'?"string":std::isalpha(c)?"name":"op"});
    }
    out.push_back({"","eof"}); return out;
}
inline const std::set<std::string> reserved={"let","set","print","fn","return","end","true","false","null","if","else","while","and","or","not"};
inline std::string identifier(const std::string& s){
    static const std::regex re("[A-Za-z][A-Za-z0-9_]*");
    if(!std::regex_match(s,re)||reserved.count(s)) fail("identificador invalido: "+s);
    return s;
}
inline bool has(const std::set<std::string>& s,const std::string& t){return s.count(t)!=0;}
struct Emitter {
    j::array code;
    size_t emit(const std::string& op,std::initializer_list<V> args={}){
        j::array a; a.emplace_back(op); for(const auto& v:args) a.push_back(v);
        code.emplace_back(std::move(a)); return code.size()-1;
    }
    void patch(size_t i){code.at(i).as_array().back()=static_cast<I>(code.size());}
};
class Expr {
    std::vector<Token> ts; size_t pos=0; unsigned depth=0; Emitter& e;
    Token peek() const {return ts.at(pos);}
    Token take(){return ts.at(pos++);}
    bool accept(const std::string& t){if(peek().text!=t)return false;take();return true;}
    void require(const std::string& t){if(!accept(t))fail("esperado "+t);}
    void atom(){
        auto t=take();
        if(t.kind=="number"){
            if(t.text.find_first_of(".eE")!=std::string::npos) e.emit("CONST",{scalar(V(std::stod(t.text)))});
            else e.emit("CONST",{V(static_cast<I>(std::stoll(t.text)))});
        } else if(t.kind=="string") e.emit("CONST",{scalar(j::parse(t.text))});
        else if(t.text=="true"||t.text=="false") e.emit("CONST",{V(t.text=="true")});
        else if(t.text=="null") e.emit("CONST",{V(nullptr)});
        else if(t.text=="("){level(0);require(")");}
        else if(t.kind=="name"){
            auto n=identifier(t.text);
            if(!accept("("))e.emit("LOAD",{V(n)});
            else{
                I count=0;
                if(!accept(")")){
                    do{level(0);++count;}while(accept(","));
                    require(")");
                }
                e.emit("CALL",{V(n),V(count)});
            }
        } else fail("expressao invalida");
    }
    void level(unsigned k){
        if(++depth>40) fail("expressao aninhada demais");
        if(k==7) atom();
        else if((k==2&&peek().text=="not")||(k==6&&(peek().text=="+"||peek().text=="-"))){
            auto op=take().text; level(k); e.emit("UNARY",{V(op)});
        }else{
            level(k+1);
            static const std::vector<std::set<std::string>> ops={{"or"},{"and"},{},{"==","!=","<","<=",">",">="},{"+","-"},{"*","/","//","%"},{}};
            std::vector<size_t> jumps;
            while(has(ops.at(k),peek().text)){
                auto op=take().text;
                if(k<=1){
                    e.emit("BOOL"); auto jump=e.emit("SHORT",{V(op),V(I(-1))});
                    level(k+1);e.emit("BOOL");e.patch(jump);
                }else{
                    level(k+1);
                    if(k==3){
                        if(has(ops[k],peek().text))jumps.push_back(e.emit("CHAIN",{V(op),V(I(-1))}));
                        else e.emit("COMPARE",{V(op)});
                    }else e.emit("BINARY",{V(op)});
                }
            }
            for(auto jump:jumps)e.patch(jump);
        }
        --depth;
    }
public:
    Expr(const std::string& s,Emitter& out):ts(lex(s)),e(out){}
    void compile(){level(0);if(peek().kind!="eof")fail("token inesperado: "+peek().text);}
};
inline std::string trim(const std::string& s){
    auto a=s.find_first_not_of(" \t\r\n"); if(a==std::string::npos)return "";
    return s.substr(a,s.find_last_not_of(" \t\r\n")-a+1);
}
inline bool starts(const std::string& s,const std::string& p){return s.rfind(p,0)==0;}
class Program {
    std::vector<std::pair<size_t,std::string>> lines; size_t pos=0; j::object functions;
    std::string block(Emitter& e,unsigned depth,bool fn){
        if(depth>40)fail("blocos aninhados demais");
        static const std::regex assign(R"((let|set) ([A-Za-z][A-Za-z0-9_]*)\s*=\s*(.+))");
        static const std::regex function(R"(fn ([A-Za-z][A-Za-z0-9_]*)\(([^()]*)\))");
        while(pos<lines.size()){
            auto line=lines[pos++];const auto& s=line.second;
            try{
                if(s=="end"||s=="else"){if(!depth)fail("bloco inesperado");return s;}
                std::smatch m;
                if(std::regex_match(s,m,assign)){
                    auto n=identifier(m[2].str());Expr(m[3].str(),e).compile();
                    e.emit(m[1]=="let"?"LET":"SET",{V(n)});
                }else if(starts(s,"print ")){
                    Expr(s.substr(6),e).compile();e.emit("PRINT");
                }else if(starts(s,"return ")&&fn){
                    Expr(s.substr(7),e).compile();e.emit("RETURN");
                }else if(starts(s,"if ")||starts(s,"while ")){
                    bool loop=starts(s,"while ");auto start=static_cast<I>(e.code.size());
                    Expr(s.substr(loop?6:3),e).compile();auto jf=e.emit("JFALSE",{V(I(-1))});
                    auto stop=block(e,depth+1,fn);
                    if(loop){if(stop!="end")fail("while exige end");e.emit("JUMP",{V(start)});e.patch(jf);}
                    else{
                        auto done=e.emit("JUMP",{V(I(-1))});e.patch(jf);
                        if(stop=="else")stop=block(e,depth+1,fn);
                        if(stop!="end")fail("if exige end");
                        e.patch(done);
                    }
                }else if(depth==0&&std::regex_match(s,m,function)){
                    auto n=identifier(m[1].str());if(functions.if_contains(n))fail("funcao duplicada");
                    j::array params;std::set<std::string> seen;auto raw=trim(m[2].str());
                    if(!raw.empty()){
                        size_t a=0;
                        while(true){
                            auto b=raw.find(',',a);auto p=identifier(trim(raw.substr(a,b==std::string::npos?b:b-a)));
                            if(!seen.insert(p).second)fail("parametro duplicado");
                            params.emplace_back(p);if(b==std::string::npos)break;a=b+1;
                        }
                    }
                    Emitter f;if(block(f,depth+1,true)!="end")fail("funcao exige end");
                    f.emit("CONST",{V(nullptr)});f.emit("RETURN");
                    functions[n]=j::object{{"params",std::move(params)},{"code",std::move(f.code)}};
                }else fail("comando invalido");
            }catch(const std::exception& ex){fail("linha "+std::to_string(line.first)+": "+ex.what());}
        }
        return "";
    }
public:
    explicit Program(const std::string& source){
        if(source.size()>100000)fail("programa grande demais");
        std::istringstream in(source);std::string s;size_t i=0;
        while(std::getline(in,s)){++i;s=trim(s);if(!s.empty()&&s[0]!='#')lines.emplace_back(i,s);}
    }
    j::object compile(){
        Emitter e;block(e,0,false);e.emit("HALT");
        return {{"format","arandu-bytecode"},{"version",1},{"main",std::move(e.code)},{"functions",std::move(functions)}};
    }
};
inline j::object compile_source(const std::string& s){return Program(s).compile();}
} // namespace arandu_compiler

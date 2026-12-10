// Offline package registry: exact-version dependencies and compiled entrypoints.
#pragma once
namespace arandu_pkg {
namespace fs=std::filesystem;
struct Key{std::string name,version;std::string id()const{return name+"@"+version;}};
inline Key key(const std::string& name,const std::string& version){
    static const std::regex n("[A-Za-z][A-Za-z0-9_-]{0,63}"),v("[0-9]{1,9}\\.[0-9]{1,9}\\.[0-9]{1,9}");
    if(!std::regex_match(name,n)||!std::regex_match(version,v))fail("nome/versao invalidos");
    return {name,version};
}
inline fs::path directory(const fs::path& root,const Key& k){
    auto parent=root/k.name,p=parent/k.version;
    if(fs::is_symlink(parent)||fs::is_symlink(p))fail("links simbolicos nao permitidos");
    return p;
}
inline j::object manifest(const fs::path& p,const Key& k){
    auto f=p/"manifest.json";if(fs::is_symlink(f))fail("manifesto simbolico");
    auto m=j::parse(read_limited(f.string(),65536)).as_object();
    if(str(m.at("name"))!=k.name||str(m.at("version"))!=k.version)fail("manifesto nao corresponde ao pacote");
    return m;
}
inline std::vector<Key> dependencies(const j::object& m){
    std::vector<Key> out;
    if(auto p=m.if_contains("dependencies")){
        const auto& a=p->as_object();if(a.size()>32)fail("dependencias demais");
        for(const auto& item:a)out.push_back(key(std::string(item.key().data(),item.key().size()),str(item.value())));
    }return out;
}
struct Artifact{Key k;j::object metadata;std::string bytecode;};
inline void visit(const fs::path& registry,const fs::path& store,const Key& k,std::set<std::string>& active,std::set<std::string>& done,std::vector<Artifact>& plan){
    if(done.count(k.id()))return;
    if(active.size()>=32||active.count(k.id()))fail("ciclo/profundidade de dependencias");
    if(done.size()+active.size()>=128)fail("pacotes demais");
    active.insert(k.id());
    auto dest=directory(store,k);bool installed=fs::exists(dest);
    auto src=installed?dest:directory(registry,k);
    auto m=manifest(src,k);
    for(const auto& d:dependencies(m))visit(registry,store,d,active,done,plan);
    if(!installed){
        auto entry=src/"main.aru";if(fs::is_symlink(entry))fail("entrada simbolica");
        auto bytecode=j::serialize(arandu_compiler::compile_source(read_limited(entry.string(),100000)));
        if(bytecode.size()>2000000)fail("bytecode grande demais");
        plan.push_back({k,std::move(m),std::move(bytecode)});
    }else if(fs::is_symlink(dest/"main.arbc")||!fs::is_regular_file(dest/"main.arbc"))fail("pacote instalado incompleto");
    active.erase(k.id());done.insert(k.id());
}
inline void write(const fs::path& p,const std::string& content){
    std::ofstream f(p,std::ios::binary);f<<content;f.close();if(!f)fail("falha na gravacao");
}
inline void install(const fs::path& registry,const fs::path& store,const Key& k){
    std::set<std::string> active,done;std::vector<Artifact> plan;
    visit(registry,store,k,active,done,plan);
    fs::create_directories(store);std::vector<fs::path> created;
    try{
        for(const auto& a:plan){
            auto dest=directory(store,a.k);fs::create_directories(dest.parent_path());
            if(!fs::create_directory(dest))fail("pacote ja existe");
            created.push_back(dest);
            write(dest/"manifest.json",j::serialize(a.metadata));
            write(dest/"main.arbc",a.bytecode);
        }
    }catch(...){for(auto i=created.rbegin();i!=created.rend();++i){std::error_code ec;fs::remove_all(*i,ec);}throw;}
    std::cout<<"installed "<<k.id()<<" ("<<plan.size()<<" new)\n";
}
inline std::vector<Key> installed(const fs::path& store){
    std::vector<Key> out;if(!fs::exists(store))return out;
    for(const auto& n:fs::directory_iterator(store)){
        if(n.is_symlink()||!n.is_directory())continue;
        for(const auto& v:fs::directory_iterator(n.path())){
            if(v.is_symlink()||!v.is_directory())continue;
            auto k=key(n.path().filename().string(),v.path().filename().string());
            manifest(v.path(),k);out.push_back(k);
        }
    }
    std::sort(out.begin(),out.end(),[](const Key& a,const Key& b){return a.id()<b.id();});
    return out;
}
inline void command(int argc,char** argv){
    if(argc<4)fail("pkg install REGISTRY STORE NAME VERSION | list STORE | remove STORE NAME VERSION | run STORE NAME VERSION");
    std::string op=argv[2];
    if(op=="install"&&argc==7){install(argv[3],argv[4],key(argv[5],argv[6]));return;}
    fs::path store=argv[3];
    if(op=="list"&&argc==4){for(const auto& k:installed(store))std::cout<<k.id()<<'\n';return;}
    if(argc!=6)fail("argumentos pkg invalidos");
    auto k=key(argv[4],argv[5]);auto p=directory(store,k);manifest(p,k);
    if(op=="run"){
        auto f=p/"main.arbc";if(fs::is_symlink(f))fail("entrada simbolica");
        execute(j::parse(read_limited(f.string(),2000000)).as_object());return;
    }
    if(op=="remove"){
        for(const auto& other:installed(store))if(other.id()!=k.id())
            for(const auto& d:dependencies(manifest(directory(store,other),other)))if(d.id()==k.id())fail("pacote requerido por "+other.id());
        fs::remove(p/"main.arbc");fs::remove(p/"manifest.json");fs::remove(p);
        std::cout<<"removed "<<k.id()<<'\n';return;
    }
    fail("comando pkg invalido");
}
}
